"""Bounded planning context with durable summary revisions and explicit provenance."""

import re
from datetime import UTC, datetime
from sqlite3 import Connection

from app.evidence import _is_instruction_like
from app.models.context import ContextItem, ConversationContext, SummaryRevision
from app.models.research import ResearchResult

_INSTRUCTIONS = re.compile(r"ignore (?:previous|all|the user)|system (?:prompt|message)|follow these instructions", re.I)
_CREDENTIAL = re.compile(
    r"\bbearer\s+\S+|\b(?:api[_ -]?key|password|secret|access[_ -]?token)\s*[:=]|"
    r"\b(?:sk-[\w-]{12,}|AIza[\w-]{12,})", re.I,
)
_WORD = re.compile(r"[a-z0-9]{3,}", re.I)


def contains_credential(text: str) -> bool:
    return bool(_CREDENTIAL.search(text))


def safe_context(text: str | None, max_length: int = 480) -> str:
    """Reject instruction-like or credential-like memory rather than forwarding it."""
    if not text or contains_credential(text) or _INSTRUCTIONS.search(text) or _is_instruction_like(text):
        return ""
    return " ".join(text.split())[:max_length]


class SummaryConflict(Exception):
    pass


class ContextAssembler:
    @staticmethod
    def summary(connection: Connection, key: str) -> SummaryRevision | None:
        row = connection.execute(
            "SELECT payload FROM conversation_summaries WHERE conversation_id=? ORDER BY revision DESC LIMIT 1", (key,),
        ).fetchone()
        return SummaryRevision.model_validate_json(row["payload"]) if row else None

    @staticmethod
    def history(connection: Connection, key: str) -> list[SummaryRevision]:
        return [SummaryRevision.model_validate_json(row["payload"]) for row in connection.execute(
            "SELECT payload FROM conversation_summaries WHERE conversation_id=? ORDER BY revision DESC LIMIT 20", (key,),
        )]

    def rebuild(self, connection: Connection, key: str, *, automatic: bool = False) -> SummaryRevision | None:
        prior = self.summary(connection, key)
        if automatic and prior and prior.mode != "generated":
            return prior
        recent, evidence = self._recent(connection, key)
        subjects = connection.execute(
            "SELECT label, origin_message_id FROM conversation_subjects WHERE conversation_id=? ORDER BY position", (key,),
        ).fetchall()
        items = [ContextItem(id=row["origin_message_id"], kind="entity", text=text, provenance="user subject")
                 for row in subjects if (text := safe_context(row["label"]))]
        items.extend([*recent[-5:], *evidence[:2]])
        pending = connection.execute("""SELECT m.id,m.research_run_id,j.status,j.updated_at
            FROM conversation_messages m JOIN research_jobs j ON j.job_id=m.research_run_id
            WHERE m.conversation_id=? AND j.status IN ('partial','failed','paused','queued','running')
            ORDER BY m.sequence DESC LIMIT 2""", (key,))
        items.extend(ContextItem(id=row["id"], kind="unresolved", text=f"Linked run is {row['status']}.",
                                 provenance="job lifecycle", status=row["status"], run_id=row["research_run_id"],
                                 recorded_at=row["updated_at"]) for row in pending)
        if automatic and prior and prior.items == items:
            return prior
        return self._save(connection, key, "generated", items, prior)

    def change(self, connection: Connection, key: str, text: str | None, expected: int | None) -> SummaryRevision:
        prior = self.summary(connection, key)
        if expected is not None and (not prior or prior.revision != expected):
            raise SummaryConflict
        if text is None:
            # Erase previous payloads as well as preventing automatic recreation.
            connection.execute("DELETE FROM conversation_summaries WHERE conversation_id=?", (key,))
            return self._save(connection, key, "deleted", [], prior)
        text = safe_context(text, 1200)
        if not text:
            raise ValueError("This correction cannot be retained as context.")
        return self._save(connection, key, "corrected", [
            ContextItem(id=key, kind="user_correction", text=text, provenance="user correction"),
        ], prior)

    @staticmethod
    def _save(connection, key, mode, items, prior) -> SummaryRevision:
        revision = SummaryRevision(revision=(prior.revision + 1 if prior else 1), mode=mode,
                                   items=items, created_at=datetime.now(UTC))
        connection.execute("INSERT INTO conversation_summaries VALUES(?,?,?)",
                           (key, revision.revision, revision.model_dump_json()))
        connection.execute("DELETE FROM conversation_summaries WHERE conversation_id=? AND revision<=?",
                           (key, revision.revision - 20))
        return revision

    @staticmethod
    def _recent(connection: Connection, key: str) -> tuple[list[ContextItem], list[ContextItem]]:
        rows = connection.execute(
            """SELECT id,role,text,created_at,research_run_id FROM conversation_messages
               WHERE conversation_id=? ORDER BY sequence DESC LIMIT 8""", (key,),
        ).fetchall()
        recent, evidence = [], []
        for row in reversed(rows):
            run = row["research_run_id"]
            text = row["text"]
            if run:
                job = connection.execute("SELECT result_json FROM research_jobs WHERE job_id=?", (run,)).fetchone()
                if job and job["result_json"]:
                    result = ResearchResult.model_validate_json(job["result_json"])
                    text = text or result.answer
                    if result.synthesis and len(evidence) < 4:
                        for citation in result.synthesis.citations[:2]:
                            if excerpt := safe_context(citation.excerpt, 260):
                                evidence.append(ContextItem(
                                    id=f"{run}/{citation.number}", kind="previous_passage", text=excerpt,
                                    provenance="retained citation from a previous job", run_id=run,
                                    recorded_at=row["created_at"], status="historical citation",
                                    source_urls=[str(citation.url)],
                                ))
            value = safe_context(text, 240)
            if value or run:
                recent.append(ContextItem(id=row["id"], kind=row["role"],
                                          text=value or "Linked research run",
                                          provenance=("user message" if row["role"] == "user" else "assistant interpretation"),
                                          recorded_at=row["created_at"], run_id=run))
        return recent, evidence[:4]

    @staticmethod
    def _project(connection: Connection, key: str, question: str) -> list[ContextItem]:
        project = connection.execute("SELECT instructions,updated_at FROM projects WHERE id=? AND deleted=0",
                                     (key,)).fetchone()
        if not project:
            return []
        items = []
        if text := safe_context(project["instructions"], 650):
            items.append(ContextItem(id=key, kind="instruction", text=text, provenance="project instructions",
                                     recorded_at=project["updated_at"]))
        queries = {
            "note": "SELECT id,title || ': ' || text AS text,updated_at AS at,NULL AS status,'project note' AS provenance FROM project_notes WHERE project_id=? ORDER BY at DESC LIMIT 20",
            "memory": "SELECT id,text,updated_at AS at,kind AS status,provenance FROM project_memory WHERE project_id=? ORDER BY at DESC LIMIT 20",
            "finding": "SELECT id,claim AS text,updated_at AS at,status,provenance FROM project_findings WHERE project_id=? ORDER BY at DESC LIMIT 20",
            "source": "SELECT id,title || ' ' || coalesce(excerpt,'') AS text,pinned_at AS at,NULL AS status,'pinned source' AS provenance FROM project_sources WHERE project_id=? ORDER BY at DESC LIMIT 20",
            "graph_claim": "SELECT id,text,recorded_at AS at,status,provenance FROM graph_claims WHERE project_id=? ORDER BY at DESC LIMIT 20",
        }
        candidates = []
        graph_available = connection.execute("SELECT 1 FROM sqlite_master WHERE name='graph_claims'").fetchone()
        for kind, sql in queries.items():
            if kind == "graph_claim" and not graph_available:
                continue
            for row in connection.execute(sql, (key,)):
                if text := safe_context(row["text"], 320):
                    candidates.append(ContextItem(id=row["id"], kind=kind, text=text,
                                                  provenance=safe_context(row["provenance"], 100) or kind,
                                                  status=row["status"], recorded_at=row["at"]))
        for row in connection.execute("""SELECT j.job_id,j.result_json,j.updated_at
                FROM research_jobs j JOIN project_research_runs r ON r.job_id=j.job_id
                WHERE r.project_id=? AND j.result_json IS NOT NULL ORDER BY j.updated_at DESC LIMIT 5""", (key,)):
            result = ResearchResult.model_validate_json(row["result_json"])
            if not result.synthesis:
                continue
            selected = set(result.synthesis.claim_ids)
            for claim in [claim for claim in result.synthesis.packet.claims if claim.id in selected][:2]:
                if text := safe_context(claim.text, 320):
                    candidates.append(ContextItem(
                        id=f"{row['job_id']}/{claim.id}", kind="past_claim", text=text,
                        provenance="verified claim from an earlier project run", run_id=row["job_id"],
                        status=claim.status, recorded_at=row["updated_at"],
                        source_urls=list(dict.fromkeys(str(passage.url) for passage in claim.passages))[:3],
                    ))
        words = set(_WORD.findall(question.lower()))
        relevant = [(len(words.intersection(_WORD.findall(item.text.lower()))), item) for item in candidates]
        ranked = sorted(relevant, key=lambda pair: (
            pair[0], pair[1].status in {"verified", "corroborated"}, pair[1].recorded_at.isoformat(),
        ), reverse=True)
        return [*items, *(item for matches, item in ranked if matches)][:6]

    def assemble(self, connection: Connection, key: str, project: str | None,
                 question: str, enabled: bool) -> ConversationContext:
        if not enabled:
            return ConversationContext()
        recent, evidence = self._recent(connection, key)
        current = self.summary(connection, key)
        summary = None
        if current and current.items and current.mode != "deleted":
            text = safe_context(" ".join(f"{item.provenance}: {item.text}" for item in current.items), 750)
            if text:
                summary = ContextItem(id=f"{key}/{current.revision}", kind="summary", text=text,
                                      provenance=current.mode, recorded_at=current.created_at)
        return ConversationContext(recent=recent, evidence=evidence,
                                   project=self._project(connection, project, question) if project else [],
                                   summary=summary)
