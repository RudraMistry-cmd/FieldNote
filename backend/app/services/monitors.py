"""Durable opt-in source checks and bounded recurring research."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from sqlite3 import Connection
from uuid import UUID, uuid4, uuid5
from zoneinfo import ZoneInfo

from app.evidence import _is_instruction_like
from app.models.monitors import Monitor, MonitorCheck, MonitorInput, Observation
from app.models.research import ResearchRequest, ResearchStatus
from app.models.source import Source
from app.services.context import safe_context
from app.services.research_jobs import ResearchJobNotFoundError, ResearchJobService
from app.storage.monitors import MonitorStore
from app.web.fetch import WebpageFetchError, WebpageFetcher

_VISIBLE = "(m.project_id IS NULL OR EXISTS (SELECT 1 FROM projects p WHERE p.id=m.project_id AND NOT p.deleted))"
_OPEN = ("queued", "running")
_CHECK_RETENTION = 30


class MonitorLimit(ValueError):
    pass


def _shift(instant: datetime, monitor: Monitor, periods: int = 1) -> datetime:
    days = 1 if monitor.cadence == "daily" else 7
    return (instant.astimezone(ZoneInfo(monitor.timezone)) + timedelta(days=days * periods)).astimezone(UTC)


class MonitorService:
    def __init__(self, store: MonitorStore, jobs: ResearchJobService, *,
                 clock: Callable[[], datetime] = lambda: datetime.now(UTC),
                 fetch: Callable[[str], Source] | None = None) -> None:
        self.store = store
        self.jobs = jobs
        self.clock = clock
        self.fetch = fetch or WebpageFetcher(timeout=12, max_bytes=1_000_000).fetch

    @staticmethod
    def _get(connection: Connection, key: UUID) -> Monitor:
        row = connection.execute(f"SELECT payload FROM monitors m WHERE id=? AND {_VISIBLE}", (str(key),)).fetchone()
        if row is None:
            raise LookupError("Monitor not found.")
        return Monitor.model_validate_json(row["payload"])

    @staticmethod
    def _save(connection: Connection, monitor: Monitor) -> None:
        connection.execute(
            """INSERT INTO monitors VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
               payload=excluded.payload,next_at=excluded.next_at,paused=excluded.paused""",
            (str(monitor.id), str(monitor.project_id) if monitor.project_id else None,
             monitor.model_dump_json(), monitor.next_at.isoformat(), monitor.paused),
        )

    @staticmethod
    def _write_check(connection: Connection, check: MonitorCheck) -> None:
        connection.execute("""INSERT INTO monitor_checks VALUES (?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
            status=excluded.status,payload=excluded.payload""",
            (str(check.id), str(check.monitor_id), check.due_at.isoformat(), check.status, check.model_dump_json()))

    def create(self, body: MonitorInput) -> Monitor:
        if not safe_context(body.title) or not safe_context(body.target):
            raise MonitorLimit("Remove credentials or unrelated instructions from the monitor.")
        now = self.clock()
        monitor = Monitor(**body.model_dump(), id=uuid4(), next_at=now, created_at=now)
        with self.store.jobs._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            if body.project_id and not connection.execute("SELECT 1 FROM projects WHERE id=? AND NOT deleted",
                                                          (str(body.project_id),)).fetchone():
                raise LookupError("Project not found.")
            if connection.execute(f"SELECT count(*) FROM monitors m WHERE {_VISIBLE}").fetchone()[0] >= 10:
                raise MonitorLimit("A workspace can keep up to 10 monitors.")
            self._save(connection, monitor)
            connection.commit()
        return monitor

    def list(self) -> list[Monitor]:
        with self.store.jobs._connection() as connection:
            return [Monitor.model_validate_json(row["payload"]) for row in connection.execute(
                f"SELECT payload FROM monitors m WHERE {_VISIBLE} ORDER BY next_at,id")]

    def history(self, key: UUID) -> list[MonitorCheck]:
        with self.store.jobs._connection() as connection:
            self._get(connection, key)
            return [MonitorCheck.model_validate_json(row["payload"]) for row in connection.execute(
                "SELECT payload FROM monitor_checks WHERE monitor_id=? ORDER BY due_at DESC LIMIT ?",
                (str(key), _CHECK_RETENTION))]

    def control(self, key: UUID, *, paused: bool | None = None, minimum_changes: int | None = None,
                delete: bool = False) -> Monitor:
        with self.store.jobs._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            monitor = self._get(connection, key)
            active = [MonitorCheck.model_validate_json(row["payload"]) for row in connection.execute(
                "SELECT payload FROM monitor_checks WHERE monitor_id=? AND status IN ('queued','running')", (str(key),))]
            if delete:
                connection.execute("DELETE FROM monitors WHERE id=?", (str(key),))
            else:
                monitor = monitor.model_copy(update={
                    "paused": paused if paused is not None else monitor.paused,
                    "minimum_changes": minimum_changes if minimum_changes is not None else monitor.minimum_changes,
                })
                self._save(connection, monitor)
            connection.commit()
        for check in active:
            if check.job_id:
                try:
                    if delete:
                        self.jobs.cancel_job(check.job_id)
                    elif paused is True:
                        self.jobs.pause_job(check.job_id)
                    elif paused is False:
                        self.jobs.resume_job(check.job_id)
                except ResearchJobNotFoundError:
                    pass
        return monitor

    def mark_read(self, key: UUID, check_id: UUID) -> MonitorCheck:
        with self.store.jobs._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._get(connection, key)
            row = connection.execute("SELECT payload FROM monitor_checks WHERE monitor_id=? AND id=? AND status='changed'",
                                     (str(key), str(check_id))).fetchone()
            if not row:
                raise LookupError("Change not found.")
            check = MonitorCheck.model_validate_json(row["payload"]).model_copy(update={"read": True})
            self._write_check(connection, check)
            connection.commit()
            return check

    def _next(self) -> tuple[Monitor, MonitorCheck] | None:
        now = self.clock()
        with self.store.jobs._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            # Start due monitors without open work before revisiting topic jobs
            # that may still be queued behind interactive work.
            row = connection.execute(f"""SELECT m.payload FROM monitors m WHERE NOT m.paused AND {_VISIBLE}
                AND next_at<=? AND NOT EXISTS (SELECT 1 FROM monitor_checks c WHERE c.monitor_id=m.id
                    AND c.status IN ('queued','running')) ORDER BY next_at,id LIMIT 1""", (now.isoformat(),)).fetchone()
            if row:
                monitor = Monitor.model_validate_json(row["payload"])
                days = 1 if monitor.cadence == "daily" else 7
                zone = ZoneInfo(monitor.timezone)
                distance = (now.astimezone(zone).date() - monitor.next_at.astimezone(zone).date()).days
                due = _shift(monitor.next_at, monitor, max(0, distance // days))
                if due > now:
                    due = _shift(due, monitor, -1)
                check_id = uuid5(monitor.id, due.isoformat())
                missed = max(0, (due.astimezone(zone).date() - monitor.next_at.astimezone(zone).date()).days // days)
                check = MonitorCheck(id=check_id, monitor_id=monitor.id, due_at=due, status="running", missed=missed,
                                     job_id=uuid5(check_id, "research") if monitor.kind != "source" else None)
                self._write_check(connection, check)
                self._save(connection, monitor.model_copy(update={"next_at": _shift(due, monitor)}))
                connection.commit()
                return monitor, check
            row = connection.execute(f"""SELECT m.payload AS monitor,c.payload AS occurrence
                FROM monitor_checks c JOIN monitors m ON m.id=c.monitor_id WHERE {_VISIBLE}
                AND c.status IN ('queued','running') AND (NOT m.paused OR json_extract(c.payload,'$.job_id') IS NOT NULL)
                ORDER BY c.due_at,c.id LIMIT 1""").fetchone()
            if row:
                return Monitor.model_validate_json(row["monitor"]), MonitorCheck.model_validate_json(row["occurrence"])
            return None

    def advance(self) -> None:
        pending = self._next()
        if not pending:
            return
        monitor, check = pending
        result = self._observe(monitor, check)
        if result is None:
            return
        observations, digest, limitation = result
        with self.store.jobs._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                self._get(connection, monitor.id)
            except LookupError:
                return
            if not connection.execute("SELECT 1 FROM monitor_checks WHERE id=? AND status='running'",
                                      (str(check.id),)).fetchone():
                return
            if limitation:
                status = "partial" if observations else "failed"
                added = removed = []
            else:
                row = connection.execute("""SELECT payload FROM monitor_checks WHERE monitor_id=? AND
                    due_at<? AND status IN ('baseline','unchanged','changed') ORDER BY due_at DESC LIMIT 1""",
                    (str(monitor.id), check.due_at.isoformat())).fetchone()
                previous = MonitorCheck.model_validate_json(row["payload"]) if row else None
                old = {(str(item.url), " ".join(item.excerpt.split())): item for item in previous.observations} if previous else {}
                new = {(str(item.url), " ".join(item.excerpt.split())): item for item in observations}
                added = [item for key, item in new.items() if key not in old][:10] if previous else []
                removed = [item for key, item in old.items() if key not in new][:10] if previous else []
                if not previous:
                    status = "baseline"
                elif previous.digest == digest:
                    status = "unchanged"
                elif max(len(added), len(removed)) < monitor.minimum_changes:
                    status = "unchanged"
                    observations, digest = previous.observations, previous.digest
                    added = removed = []
                    limitation = "Changes were below the alert threshold. The prior baseline was retained."
                else:
                    status = "changed"
            self._write_check(connection, check.model_copy(update={
                "finished_at": self.clock(), "status": status, "digest": digest,
                "observations": observations, "added": added, "removed": removed, "limitation": limitation,
            }))
            connection.execute("""DELETE FROM monitor_checks WHERE monitor_id=? AND id NOT IN
                (SELECT id FROM monitor_checks WHERE monitor_id=? ORDER BY due_at DESC LIMIT ?)""",
                (str(monitor.id), str(monitor.id), _CHECK_RETENTION))
            connection.commit()

    def _observe(self, monitor: Monitor, check: MonitorCheck) -> tuple[list[Observation], str | None, str | None] | None:
        if check.job_id:
            try:
                job = self.jobs.get_job(check.job_id)
            except ResearchJobNotFoundError:
                if not monitor.paused:
                    objective = {
                        "topic": "Find current public primary evidence",
                        "project": "Find current public primary evidence for the project topic",
                        "regulatory": "Find current official policy, jurisdiction, and effective dates",
                        "organization": "Find current public announcements and official updates",
                    }[monitor.kind]
                    self.jobs.create_job(ResearchRequest(
                        question=f"{objective} about {monitor.target}",
                        project_id=monitor.project_id, monitor_id=monitor.id,
                    ), job_id=check.job_id)
                return None
            if job.status in {ResearchStatus.QUEUED, ResearchStatus.RUNNING, ResearchStatus.PAUSED}:
                return None
            observations = [Observation(url=citation.url, excerpt=citation.excerpt, locator=citation.locator)
                            for citation in job.result.synthesis.citations[:20]
                            if not _is_instruction_like(citation.excerpt)] if job.result and job.result.synthesis else []
            if not observations or job.status != ResearchStatus.COMPLETED:
                return observations, None, "Only partial or no verified evidence was collected. The prior baseline was retained."
        else:
            try:
                source = self.fetch(monitor.target)
            except WebpageFetchError as error:
                return [], None, f"Source retrieval could not complete ({error.code}). The prior baseline was retained."
            sections = [(page.text, f"page {page.page_number}") for page in source.pages]
            if not sections:
                sections = [(source.extracted_text or "", None)]
            observations = []
            for content, locator in sections:
                observations.extend(Observation(url=source.url, excerpt=line[:650], locator=locator)
                                    for part in content.splitlines() if (line := part.strip())
                                    and not _is_instruction_like(line))
                if len(observations) >= 60:
                    break
            observations = observations[:60]
            if not observations:
                return [], None, "No usable text was retained. The prior baseline was retained."
        normalized = sorted({(str(item.url), " ".join(item.excerpt.split())) for item in observations})
        digest = sha256(repr(normalized).encode()).hexdigest()
        return observations, digest, None
