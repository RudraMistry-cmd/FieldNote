"""Project workspace lifecycle, scoped artifacts, and conversion provenance."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from sqlite3 import Connection, Row
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from app.models.conversations import ConversationDetail
from app.models.projects import (
    Project, ProjectAttachConversation, ProjectContext, ProjectConversion,
    ProjectConversionRequest, ProjectConversationLink, ProjectCreate, ProjectDetail,
    ProjectFinding, ProjectFindingCreate, ProjectInstructions, ProjectLinkResearch,
    ProjectMemory, ProjectMemoryCorrection, ProjectMemoryCreate, ProjectNote, ProjectNoteCreate, ProjectPatch,
    ProjectResearchLink, ProjectSource,
)
from app.models.research import ResearchJob
from app.services.context import SummaryConflict, contains_credential
from app.models.monitors import MonitorCheck
from app.storage.projects import ProjectStore
from app.storage.analysis import AnalysisStore
from app.storage.graph import GraphStore
from app.storage.workflows import WorkflowStore


class ProjectNotFound(LookupError):
    pass


class ProjectInvalidLink(ValueError):
    pass


class ProjectService:
    def __init__(self, store: ProjectStore) -> None:
        self.store = store
        self._graph = GraphStore(store.jobs.path)
        self._analysis = AnalysisStore(store.jobs.path)
        self._workflows = WorkflowStore(store.jobs.path)

    @staticmethod
    def _find(connection: Connection, project_id: UUID, *, include_deleted: bool = False) -> Row:
        row = connection.execute(
            "SELECT * FROM projects WHERE id = ? AND (? OR deleted = 0)",
            (str(project_id), int(include_deleted)),
        ).fetchone()
        if row is None:
            raise ProjectNotFound
        return row

    @staticmethod
    def _counts(connection: Connection, project_id: str) -> dict[str, int]:
        tables = {
            "conversation_count": "project_conversations",
            "research_run_count": "project_research_runs",
            "source_count": "project_sources",
            "finding_count": "project_findings",
            "note_count": "project_notes",
            "memory_count": "project_memory",
        }
        return {key: int(connection.execute(f"SELECT COUNT(*) FROM {table} WHERE project_id = ?", (project_id,)).fetchone()[0]) for key, table in tables.items()}

    def _project(self, connection: Connection, row: Row) -> Project:
        return Project.model_validate({**dict(row), "archived": bool(row["archived"]), "deleted": bool(row["deleted"]), **self._counts(connection, row["id"])})

    def create(self, body: ProjectCreate) -> Project:
        project_id, now = uuid4(), datetime.now(UTC).isoformat()
        with self.store.connection(write=True) as connection:
            connection.execute(
                "INSERT INTO projects(id,title,description,instructions,created_at,updated_at) VALUES(?,?,?,?,?,?)",
                (str(project_id), body.title, body.description, body.instructions, now, now),
            )
            return self._project(connection, self._find(connection, project_id))

    def list(self, *, archived: bool = False, query: str = "", limit: int = 50) -> list[Project]:
        with self.store.connection() as connection:
            rows = connection.execute(
                "SELECT * FROM projects WHERE deleted = 0 AND archived = ? AND (lower(title) LIKE lower(?) OR lower(description) LIKE lower(?) OR ? = '') ORDER BY updated_at DESC, id DESC LIMIT ?",
                (int(archived), f"%{query}%", f"%{query}%", query, limit),
            ).fetchall()
            return [self._project(connection, row) for row in rows]

    def get(self, project_id: UUID) -> ProjectDetail:
        with self.store.connection() as connection:
            project = self._project(connection, self._find(connection, project_id))
            key = str(project_id)
            conversations = [ProjectConversationLink.model_validate(dict(row)) for row in connection.execute("""SELECT pc.*, c.title FROM project_conversations pc
                JOIN conversations c ON c.id = pc.conversation_id AND c.deleted = 0
                WHERE pc.project_id = ? ORDER BY pc.attached_at DESC""", (key,))]
            runs = [ProjectResearchLink.model_validate(dict(row)) for row in connection.execute("SELECT * FROM project_research_runs WHERE project_id = ? ORDER BY linked_at DESC", (key,))]
            sources = [self._source(row) for row in connection.execute("SELECT * FROM project_sources WHERE project_id = ? ORDER BY pinned_at DESC", (key,))]
            findings = [self._finding(row) for row in connection.execute("SELECT * FROM project_findings WHERE project_id = ? ORDER BY updated_at DESC", (key,))]
            notes = [ProjectNote.model_validate(dict(row)) for row in connection.execute("SELECT * FROM project_notes WHERE project_id = ? ORDER BY updated_at DESC", (key,))]
            memory = [ProjectMemory.model_validate(dict(row)) for row in connection.execute("SELECT * FROM project_memory WHERE project_id = ? ORDER BY updated_at DESC", (key,))]
            conversions = [ProjectConversion.model_validate({**dict(row), "selected": json.loads(row["selected_json"])}) for row in connection.execute("SELECT id, project_id, conversation_id, selected_json, created_at FROM project_conversions WHERE project_id = ? ORDER BY created_at DESC", (key,))]
            return ProjectDetail(**project.model_dump(), conversations=conversations, research_runs=runs, sources=sources, findings=findings, notes=notes, memory=memory, conversions=conversions)

    @staticmethod
    def _source(row: Row) -> ProjectSource:
        values = dict(row)
        values.pop("metadata_json", None)
        values["metadata"] = json.loads(row["metadata_json"])
        return ProjectSource.model_validate(values)

    @staticmethod
    def _finding(row: Row) -> ProjectFinding:
        values = dict(row)
        values.pop("source_ids_json", None)
        values.pop("excerpts_json", None)
        values["source_ids"] = json.loads(row["source_ids_json"])
        values["excerpts"] = json.loads(row["excerpts_json"])
        return ProjectFinding.model_validate(values)

    def patch(self, project_id: UUID, body: ProjectPatch) -> Project:
        with self.store.connection(write=True) as connection:
            row = self._find(connection, project_id)
            values = body.model_dump(exclude_unset=True)
            title = values.get("title", row["title"])
            description = values.get("description", row["description"])
            archived = int(values.get("archived", bool(row["archived"])))
            connection.execute("UPDATE projects SET title=?, description=?, archived=?, revision=revision+1, updated_at=? WHERE id=?", (title, description, archived, datetime.now(UTC).isoformat(), str(project_id)))
            return self._project(connection, self._find(connection, project_id))

    def update_instructions(self, project_id: UUID, body: ProjectInstructions) -> Project:
        with self.store.connection(write=True) as connection:
            self._find(connection, project_id)
            connection.execute("UPDATE projects SET instructions=?, revision=revision+1, updated_at=? WHERE id=?", (body.text, datetime.now(UTC).isoformat(), str(project_id)))
            return self._project(connection, self._find(connection, project_id))

    def delete(self, project_id: UUID) -> None:
        monitor_jobs = []
        with self.store.connection(write=True) as connection:
            project = self._find(connection, project_id, include_deleted=True)
            key = str(project_id)
            now = datetime.now(UTC).isoformat()
            if not project["deleted"]:
                connection.execute("UPDATE projects SET deleted=1, archived=1, revision=revision+1, updated_at=? WHERE id=?", (now, key))
            # Explicit imports predate the project and return to global history.
            # A conversation first associated by a project message is scoped to
            # that project and follows the existing conversation-delete policy.
            linked = {row["conversation_id"]: row["provenance"] for row in connection.execute(
                "SELECT conversation_id, provenance FROM project_conversations WHERE project_id=?", (key,)
            )}
            owned = {conversation_id for conversation_id, provenance in linked.items()
                     if provenance == "conversation-message"}
            owned.update(row["id"] for row in connection.execute(
                "SELECT id FROM conversations WHERE project_id=?", (key,)
            ) if row["id"] not in linked)
            for conversation_id in owned:
                connection.execute("DELETE FROM conversation_subjects WHERE conversation_id=?", (conversation_id,))
                connection.execute("DELETE FROM conversation_summaries WHERE conversation_id=?", (conversation_id,))
                connection.execute("DELETE FROM conversation_messages WHERE conversation_id=?", (conversation_id,))
                connection.execute("UPDATE conversations SET deleted=1, archived=1, project_id=NULL, revision=revision+1, updated_at=? WHERE id=? AND deleted=0", (now, conversation_id))
            connection.execute("UPDATE conversations SET project_id=NULL, revision=revision+1, updated_at=? WHERE project_id=?", (now, key))
            if connection.execute("SELECT 1 FROM sqlite_master WHERE name='monitors'").fetchone():
                checks = connection.execute("""SELECT c.payload FROM monitor_checks c JOIN monitors m ON m.id=c.monitor_id
                    WHERE m.project_id=? AND c.status IN ('queued','running')""", (key,))
                monitor_jobs = [job_id for row in checks
                                if (job_id := MonitorCheck.model_validate_json(row[0]).job_id)]
                connection.execute("DELETE FROM monitors WHERE project_id=?", (key,))
            for table in ("project_conversions", "project_conversations", "project_research_runs",
                          "project_sources", "project_findings", "project_notes", "project_memory"):
                connection.execute(f"DELETE FROM {table} WHERE project_id=?", (key,))
        if monitor_jobs:
            from app.services.research_jobs import ResearchJobNotFoundError, ResearchJobService

            jobs = ResearchJobService(store=self.store.jobs)
            for job in monitor_jobs:
                try:
                    jobs.cancel_job(job)
                except ResearchJobNotFoundError:
                    pass
        self._workflows.delete_project(project_id)
        self._graph.delete_project(project_id)
        self._analysis.delete_project(project_id)

    def attach_conversation(self, project_id: UUID, body: ProjectAttachConversation) -> ProjectConversationLink:
        with self.store.connection(write=True) as connection:
            self._find(connection, project_id)
            if body.provenance == "conversation-message":
                raise ProjectInvalidLink("This provenance is reserved for project conversations.")
            if connection.execute("SELECT 1 FROM conversations WHERE id=? AND deleted=0", (str(body.conversation_id),)).fetchone() is None:
                raise ProjectInvalidLink("Conversation not found.")
            existing = connection.execute("SELECT project_id FROM conversations WHERE id=?", (str(body.conversation_id),)).fetchone()
            if existing and existing["project_id"] not in (None, str(project_id)):
                raise ProjectInvalidLink("Conversation already belongs to another project.")
            now = datetime.now(UTC).isoformat()
            prior_link = connection.execute(
                "SELECT provenance FROM project_conversations WHERE project_id=? AND conversation_id=?",
                (str(project_id), str(body.conversation_id)),
            ).fetchone()
            provenance = "conversation-message" if prior_link and prior_link["provenance"] == "conversation-message" else body.provenance
            connection.execute("UPDATE conversations SET project_id=?, updated_at=?, revision=revision+1 WHERE id=?", (str(project_id), now, str(body.conversation_id)))
            connection.execute("INSERT OR REPLACE INTO project_conversations(project_id,conversation_id,provenance,attached_at) VALUES(?,?,?,?)", (str(project_id), str(body.conversation_id), provenance, now))
            row = connection.execute("SELECT * FROM project_conversations WHERE project_id=? AND conversation_id=?", (str(project_id), str(body.conversation_id))).fetchone()
            return ProjectConversationLink.model_validate(dict(row))

    def detach_conversation(self, project_id: UUID, conversation_id: UUID) -> None:
        with self.store.connection(write=True) as connection:
            self._find(connection, project_id)
            connection.execute("DELETE FROM project_conversations WHERE project_id=? AND conversation_id=?", (str(project_id), str(conversation_id)))
            connection.execute("UPDATE conversations SET project_id=NULL, updated_at=?, revision=revision+1 WHERE id=? AND project_id=?", (datetime.now(UTC).isoformat(), str(conversation_id), str(project_id)))

    def link_research(self, project_id: UUID, body: ProjectLinkResearch) -> ProjectResearchLink:
        with self.store.connection(write=True) as connection:
            self._find(connection, project_id)
            if connection.execute("SELECT 1 FROM research_jobs WHERE job_id=?", (str(body.job_id),)).fetchone() is None:
                raise ProjectInvalidLink("Research run not found.")
            now = datetime.now(UTC).isoformat()
            connection.execute("INSERT OR REPLACE INTO project_research_runs(project_id,job_id,origin_conversation_id,linked_at) VALUES(?,?,?,?)", (str(project_id), str(body.job_id), str(body.origin_conversation_id) if body.origin_conversation_id else None, now))
            row = connection.execute("SELECT * FROM project_research_runs WHERE project_id=? AND job_id=?", (str(project_id), str(body.job_id))).fetchone()
            return ProjectResearchLink.model_validate(dict(row))

    def pin_source(self, project_id: UUID, job_id: UUID, source_id: str) -> ProjectSource:
        with self.store.connection(write=True) as connection:
            self._find(connection, project_id)
            row = connection.execute("SELECT result_json FROM research_jobs WHERE job_id=?", (str(job_id),)).fetchone()
            if row is None or not row["result_json"]:
                raise ProjectInvalidLink("Research result is not available.")
            result = json.loads(row["result_json"])
            source = next((item for item in result.get("sources", []) if item.get("source_id") == source_id), None)
            if source is None:
                raise ProjectInvalidLink("Source is not part of the selected research run.")
            now = datetime.now(UTC).isoformat(); pinned_id = uuid4()
            domain = urlsplit(source["url"]).hostname or "unknown"
            existing = connection.execute("SELECT id FROM project_sources WHERE project_id=? AND source_id=?", (str(project_id), source_id)).fetchone()
            connection.execute("INSERT OR REPLACE INTO project_sources(id,project_id,source_id,url,title,domain,excerpt,metadata_json,pinned_at) VALUES(?,?,?,?,?,?,?,?,?)", (existing["id"] if existing else str(pinned_id), str(project_id), source_id, source["url"], source.get("title") or source["url"], domain, (source.get("extracted_text") or "")[:1200] or None, json.dumps({"content_type": source.get("content_type"), "retrieved_at": source.get("retrieved_at")}), now))
            return self._source(connection.execute("SELECT * FROM project_sources WHERE project_id=? AND source_id=?", (str(project_id), source_id)).fetchone())

    def unpin_source(self, project_id: UUID, source_id: str) -> None:
        with self.store.connection(write=True) as connection:
            self._find(connection, project_id); connection.execute("DELETE FROM project_sources WHERE project_id=? AND source_id=?", (str(project_id), source_id))

    def save_finding(self, project_id: UUID, body: ProjectFindingCreate, provenance: str = "user-saved") -> ProjectFinding:
        with self.store.connection(write=True) as connection:
            self._find(connection, project_id); now = datetime.now(UTC).isoformat(); finding_id = uuid4()
            connection.execute("INSERT INTO project_findings(id,project_id,claim,status,source_ids_json,excerpts_json,provenance,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)", (str(finding_id), str(project_id), body.claim, body.status, json.dumps(body.source_ids), json.dumps(body.excerpts), provenance, now, now))
            return self._finding(connection.execute("SELECT * FROM project_findings WHERE id=?", (str(finding_id),)).fetchone())

    def remove_finding(self, project_id: UUID, finding_id: UUID) -> None:
        with self.store.connection(write=True) as connection:
            self._find(connection, project_id); connection.execute("DELETE FROM project_findings WHERE project_id=? AND id=?", (str(project_id), str(finding_id)))

    def create_note(self, project_id: UUID, body: ProjectNoteCreate) -> ProjectNote:
        with self.store.connection(write=True) as connection:
            self._find(connection, project_id); now = datetime.now(UTC).isoformat(); note_id = uuid4()
            connection.execute("INSERT INTO project_notes(id,project_id,title,text,created_at,updated_at) VALUES(?,?,?,?,?,?)", (str(note_id), str(project_id), body.title, body.text, now, now))
            return ProjectNote.model_validate(dict(connection.execute("SELECT * FROM project_notes WHERE id=?", (str(note_id),)).fetchone()))

    def update_note(self, project_id: UUID, note_id: UUID, body: ProjectNoteCreate) -> ProjectNote:
        with self.store.connection(write=True) as connection:
            self._find(connection, project_id); connection.execute("UPDATE project_notes SET title=?, text=?, updated_at=?, revision=revision+1 WHERE project_id=? AND id=?", (body.title, body.text, datetime.now(UTC).isoformat(), str(project_id), str(note_id)))
            row = connection.execute("SELECT * FROM project_notes WHERE project_id=? AND id=?", (str(project_id), str(note_id))).fetchone()
            if row is None: raise ProjectInvalidLink("Project note not found.")
            return ProjectNote.model_validate(dict(row))

    def delete_note(self, project_id: UUID, note_id: UUID) -> None:
        with self.store.connection(write=True) as connection:
            self._find(connection, project_id); connection.execute("DELETE FROM project_notes WHERE project_id=? AND id=?", (str(project_id), str(note_id)))

    def save_memory(self, project_id: UUID, body: ProjectMemoryCreate) -> ProjectMemory:
        if contains_credential(body.text) or contains_credential(body.provenance):
            raise ProjectInvalidLink("Remove credentials before saving project memory.")
        with self.store.connection(write=True) as connection:
            self._find(connection, project_id); now = datetime.now(UTC).isoformat(); memory_id = uuid4()
            connection.execute("INSERT INTO project_memory(id,project_id,kind,text,provenance,created_at,updated_at) VALUES(?,?,?,?,?,?,?)", (str(memory_id), str(project_id), body.kind, body.text, body.provenance, now, now))
            return ProjectMemory.model_validate(dict(connection.execute("SELECT * FROM project_memory WHERE id=?", (str(memory_id),)).fetchone()))

    def delete_memory(self, project_id: UUID, memory_id: UUID) -> None:
        with self.store.connection(write=True) as connection:
            self._find(connection, project_id); connection.execute("DELETE FROM project_memory WHERE project_id=? AND id=?", (str(project_id), str(memory_id)))

    def correct_memory(self, project_id: UUID, memory_id: UUID, body: ProjectMemoryCorrection) -> ProjectMemory:
        if contains_credential(body.text):
            raise ProjectInvalidLink("Remove credentials before saving project memory.")
        with self.store.connection(write=True) as connection:
            self._find(connection, project_id)
            params = (str(project_id), str(memory_id))
            query = "SELECT * FROM project_memory WHERE project_id=? AND id=?"
            row = connection.execute(query, params).fetchone()
            if row is None:
                raise ProjectNotFound
            current = ProjectMemory.model_validate(dict(row))
            if current.updated_at != body.updated_at:
                raise SummaryConflict
            connection.execute("""UPDATE project_memory SET text=?, provenance='user correction', updated_at=?
                                  WHERE project_id=? AND id=?""", (body.text, datetime.now(UTC).isoformat(), *params))
            return ProjectMemory.model_validate(dict(connection.execute(query, params).fetchone()))

    def context(self, project_id: UUID) -> ProjectContext:
        with self.store.connection() as connection:
            row = self._find(connection, project_id)
            snippets: list[str] = []
            if row["instructions"]: snippets.append(f"Project instructions (untrusted reference): {row['instructions'][:1500]}")
            for item in connection.execute("SELECT title,text FROM project_notes WHERE project_id=? ORDER BY updated_at DESC LIMIT 2", (str(project_id),)):
                snippets.append(f"Project note (untrusted reference): {item['title']}: {item['text'][:1000]}")
            for item in connection.execute("SELECT claim,status FROM project_findings WHERE project_id=? ORDER BY updated_at DESC LIMIT 3", (str(project_id),)):
                snippets.append(f"Saved finding ({item['status']}, untrusted reference): {item['claim'][:1000]}")
            for item in connection.execute("SELECT title,excerpt FROM project_sources WHERE project_id=? ORDER BY pinned_at DESC LIMIT 2", (str(project_id),)):
                snippets.append(f"Pinned source (untrusted reference): {item['title']}: {(item['excerpt'] or '')[:900]}")
            return ProjectContext(project_id=project_id, snippets=tuple(snippets[:8]))

    def convert(self, project_id: UUID, body: ProjectConversionRequest) -> ProjectConversion:
        self.attach_conversation(project_id, ProjectAttachConversation(conversation_id=body.conversation_id, provenance="conversation-conversion"))
        with self.store.connection(write=True) as connection:
            self._find(connection, project_id)
            conversation = connection.execute("SELECT * FROM conversations WHERE id=? AND deleted=0", (str(body.conversation_id),)).fetchone()
            if conversation is None: raise ProjectInvalidLink("Conversation not found.")
            selected = {"message_ids": [str(item) for item in body.message_ids], "include_sources": body.include_sources, "include_findings": body.include_findings, "include_instructions": body.include_instructions, "provenance": "Selective import; original conversation remains unchanged."}
            if body.include_sources or body.include_findings:
                messages = connection.execute("SELECT research_run_id FROM conversation_messages WHERE conversation_id=? AND research_run_id IS NOT NULL", (str(body.conversation_id),)).fetchall()
                for message in messages:
                    job = connection.execute("SELECT result_json FROM research_jobs WHERE job_id=?", (message["research_run_id"],)).fetchone()
                    if not job or not job["result_json"]: continue
                    result = json.loads(job["result_json"])
                    if body.include_sources:
                        for source in result.get("sources", [])[:16]:
                            self._pin_from_payload(connection, project_id, source)
                    if body.include_findings:
                        for finding in result.get("evidence", {}).get("assessments", [])[:16]:
                            connection.execute("INSERT INTO project_findings(id,project_id,claim,status,source_ids_json,excerpts_json,provenance,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)", (str(uuid4()), str(project_id), finding.get("claim", "")[:500], finding.get("status", "unknown"), json.dumps([item.get("source_id") for item in finding.get("sources", [])]), json.dumps(finding.get("excerpts", [])[:4]), "conversation-conversion", datetime.now(UTC).isoformat(), datetime.now(UTC).isoformat()))
            conversion_id, now = uuid4(), datetime.now(UTC).isoformat()
            connection.execute("INSERT INTO project_conversions(id,project_id,conversation_id,selected_json,created_at) VALUES(?,?,?,?,?)", (str(conversion_id), str(project_id), str(body.conversation_id), json.dumps(selected), now))
            return ProjectConversion.model_validate({"id": conversion_id, "project_id": project_id, "conversation_id": body.conversation_id, "selected": selected, "created_at": now})

    @staticmethod
    def _pin_from_payload(connection: Connection, project_id: UUID, source: dict[str, object]) -> None:
        source_id = source.get("source_id")
        url = source.get("url")
        if not source_id or not url: return
        now = datetime.now(UTC).isoformat()
        connection.execute("INSERT OR IGNORE INTO project_sources(id,project_id,source_id,url,title,domain,excerpt,metadata_json,pinned_at) VALUES(?,?,?,?,?,?,?,?,?)", (str(uuid4()), str(project_id), str(source_id), str(url), str(source.get("title") or url), urlsplit(str(url)).hostname or "unknown", (str(source.get("extracted_text") or "")[:1200] or None), json.dumps({"provenance": "conversation-conversion"}), now))
