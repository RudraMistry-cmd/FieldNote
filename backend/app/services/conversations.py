"""Manage research conversations and project linked job results into their histories."""

import re
from datetime import UTC, datetime
from sqlite3 import Connection, Row
from uuid import UUID, uuid4

from app.evidence import _is_instruction_like
from app.models.conversations import AttachmentReference, Conversation, ConversationDetail, ConversationMessage, SendMessage
from app.models.context import ConversationContext, SummaryRevision
from app.models.evidence import EvidenceReport, EvidenceStatus
from app.models.research import ResearchJob, ResearchRequest, ResearchStatus
from app.models.source import SourceReference
from app.storage.conversations import ConversationStore
from app.subjects import resolve_subject
from app.services.context import ContextAssembler, safe_context
from app.synthesis import fallback_answer


class ConversationNotFound(LookupError):
    pass


class ConversationArchived(ValueError):
    pass


def _automatic_title(question: str) -> str:
    """Keep a readable first-clause label; the full question remains in the message."""
    normalized = " ".join(question.split())
    lead = re.split(r"(?<=[!?;])\s+|(?<=\.)\s+(?=[A-Z])", normalized, maxsplit=1)[0]
    if len(lead) <= 64:
        return lead
    prefix = lead[:63].rsplit(" ", 1)[0] or lead[:63]
    return f"{prefix.rstrip(' ,;:')}…"


class ConversationService:
    def __init__(self, store: ConversationStore) -> None:
        self.store = store
        self.context_assembler = ContextAssembler()

    def inspect_context(self, conversation_id: UUID, question: str, enabled: bool) -> ConversationContext:
        key = str(conversation_id)
        with self.store.connection() as connection:
            row = self._find(connection, conversation_id)
            return self.context_assembler.assemble(
                connection, key, row["project_id"] if "project_id" in row.keys() else None, question, enabled,
            )

    def summary_history(self, conversation_id: UUID) -> list[SummaryRevision]:
        with self.store.connection() as connection:
            self._find(connection, conversation_id)
            return self.context_assembler.history(connection, str(conversation_id))

    def rebuild_summary(self, conversation_id: UUID) -> SummaryRevision | None:
        with self.store.connection(write=True) as connection:
            self._find(connection, conversation_id)
            return self.context_assembler.rebuild(connection, str(conversation_id))

    def correct_summary(self, conversation_id: UUID, text: str | None, revision: int | None) -> SummaryRevision:
        with self.store.connection(write=True) as connection:
            self._find(connection, conversation_id)
            return self.context_assembler.change(connection, str(conversation_id), text, revision)

    @staticmethod
    def _find(connection: Connection, conversation_id: UUID) -> Row:
        row = connection.execute(
            "SELECT * FROM conversations WHERE id = ? AND deleted = 0", (str(conversation_id),),
        ).fetchone()
        if row is None:
            raise ConversationNotFound
        return row

    def create(self, title: str) -> Conversation:
        conversation_id, now = uuid4(), datetime.now(UTC).isoformat()
        with self.store.connection(write=True) as connection:
            connection.execute(
                "INSERT INTO conversations(id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (str(conversation_id), title, now, now),
            )
            return Conversation.model_validate(dict(self._find(connection, conversation_id)))

    def list(self, query: str, archived: bool, limit: int) -> list[Conversation]:
        with self.store.connection() as connection:
            # Older conversation-only stores may not have the project migration.
            # Once present, either ownership column or link table scopes the
            # conversation away from the global list and conversion picker.
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(conversations)")}
            has_links = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='project_conversations'"
            ).fetchone() is not None
            scope = (" AND c.project_id IS NULL" if "project_id" in columns else "")
            if has_links:
                scope += (" AND NOT EXISTS (SELECT 1 FROM project_conversations pc "
                          "WHERE pc.conversation_id = c.id)")
            rows = connection.execute(
                f"""SELECT c.* FROM conversations c WHERE c.deleted = 0 AND c.archived = ?{scope}
                AND (instr(lower(c.title), lower(?)) > 0 OR ? = '' OR EXISTS (
                    SELECT 1 FROM conversation_messages m WHERE m.conversation_id = c.id
                    AND instr(lower(m.text), lower(?)) > 0))
                ORDER BY c.updated_at DESC, c.id DESC LIMIT ?""",
                (archived, query, query, query, limit),
            )
            return [Conversation.model_validate(dict(row)) for row in rows]

    def get(self, conversation_id: UUID) -> ConversationDetail:
        with self.store.connection() as connection:
            conversation = dict(self._find(connection, conversation_id))
            rows = connection.execute(
                "SELECT * FROM conversation_messages WHERE conversation_id = ? ORDER BY sequence",
                (str(conversation_id),),
            ).fetchall()
            return ConversationDetail(**conversation, messages=[self._message(connection, row) for row in rows],
                                      active_subjects=list(self.store.subjects(connection, str(conversation_id))))

    def _message(self, connection: Connection, row: Row) -> ConversationMessage:
        values = dict(row)
        job_id = row["research_run_id"]
        if job_id is None:
            return ConversationMessage(**values, status=ResearchStatus.COMPLETED)
        job = self.store.get_job(connection, job_id)
        if job is None:
            return ConversationMessage(**values, status=ResearchStatus.FAILED, progress="Research run is unavailable.")
        result = job.result
        if not row["reused"]:
            values["text"] = result.answer if result else None
        values["revision"] = job.revision
        return ConversationMessage(
            **values, status=job.status, progress=job.progress.message, diagnostic=job.progress.diagnostic,
            context_used=None if row["reused"] else job.request.context,
            attachments=[AttachmentReference(kind=item.kind, name=item.name, mime_type=item.mime_type,
                                             size_bytes=item.size_bytes, url=str(item.url) if item.url else None)
                         for item in job.request.attachments],
            sources=[SourceReference(url=source.url, source_id=source.source_id)
                     for source in result.sources] if result else [],
        )

    def update(
        self, conversation_id: UUID, *, title: str | None = None,
        archived: bool | None = None, deleted: bool = False,
    ) -> Conversation:
        with self.store.connection(write=True) as connection:
            row = self._find(connection, conversation_id)
            connection.execute(
                """UPDATE conversations SET title = ?, archived = ?, deleted = ?,
                revision = revision + 1, updated_at = ? WHERE id = ?""",
                (title if title is not None else row["title"],
                 archived if archived is not None else row["archived"],
                 deleted, datetime.now(UTC).isoformat(), str(conversation_id)),
            )
            if deleted:
                self.store.set_subjects(connection, str(conversation_id), ())
                connection.execute("DELETE FROM conversation_summaries WHERE conversation_id=?", (str(conversation_id),))
                connection.execute("DELETE FROM conversation_messages WHERE conversation_id = ?", (str(conversation_id),))
            updated = connection.execute(
                "SELECT * FROM conversations WHERE id = ?", (str(conversation_id),),
            ).fetchone()
            return Conversation.model_validate(dict(updated))

    def send(self, conversation_id: UUID, message: SendMessage) -> ConversationDetail:
        key, now = str(conversation_id), datetime.now(UTC).isoformat()
        user_id, assistant_id = str(uuid4()), str(uuid4())
        with self.store.connection(write=True) as connection:
            conversation = self._find(connection, conversation_id)
            if conversation["archived"]:
                raise ConversationArchived
            conversation_project = conversation["project_id"] if "project_id" in conversation.keys() else None
            project_id = str(message.project_id) if message.project_id else conversation_project
            if project_id:
                project = connection.execute("SELECT id FROM projects WHERE id=? AND deleted=0", (project_id,)).fetchone()
                if project is None:
                    raise ConversationNotFound
                link = connection.execute("SELECT 1 FROM project_conversations WHERE project_id=? AND conversation_id=?", (project_id, key)).fetchone()
                if link is None:
                    if conversation_project and conversation_project != project_id:
                        raise ConversationArchived
                    now_project = datetime.now(UTC).isoformat()
                    connection.execute("UPDATE conversations SET project_id=?, updated_at=?, revision=revision+1 WHERE id=?", (project_id, now_project, key))
                    connection.execute("INSERT INTO project_conversations(project_id,conversation_id,provenance,attached_at) VALUES(?,?,?,?)", (project_id, key, "conversation-message", now_project))
            prior = connection.execute(
                """SELECT u.id, u.text, a.research_run_id FROM conversation_messages u
                JOIN conversation_messages a ON a.reply_to = u.id AND a.role = 'assistant'
                WHERE u.conversation_id = ? AND u.role = 'user'
                ORDER BY u.sequence DESC LIMIT 4""", (key,),
            ).fetchall()
            stored_subjects = self.store.subjects(connection, key)
            subjects = stored_subjects
            if not subjects:
                for row in reversed(prior):
                    subjects = resolve_subject(row["text"], UUID(row["id"]), subjects).active
            resolution = resolve_subject(message.text, UUID(user_id), subjects)
            if message.use_memory:
                current_summary = self.context_assembler.summary(connection, key)
                if current_summary and current_summary.mode == "generated":
                    self.context_assembler.rebuild(connection, key, automatic=True)
            context = self.context_assembler.assemble(connection, key, project_id, resolution.question, message.use_memory)
            request = ResearchRequest(
                question=resolution.question,
                language=message.language,
                response_language=message.response_language,
                original_question=message.text if resolution.question != message.text else None,
                subject=resolution.selected,
                project_id=project_id,
                attachments=message.attachments,
                prior_user_questions=tuple(text for row in reversed(prior) if (text := safe_context(row["text"], 500)))
                if message.use_memory else (),
                project_context=tuple(f"{item.provenance} (untrusted reference): {item.text}" for item in context.project),
                context=context,
            )
            previous_id = prior[0]["research_run_id"] if prior else None
            previous = self.store.get_job(connection, previous_id) if previous_id else None
            reused = (
                self._verified_summary(previous, request)
                if (message.reuse_verified and prior and prior[0]["text"] == message.text
                    and previous and previous.request.question == request.question
                    and not resolution.clarification) else None
            )
            if resolution.clarification:
                run_id = None
            elif reused:
                run_id = previous_id
            else:
                job = ResearchJob(
                    job_id=uuid4(), request=request, parent_job_id=previous.job_id if previous else None,
                )
                self.store.enqueue(connection, job)
                if project_id:
                    connection.execute("INSERT OR REPLACE INTO project_research_runs(project_id,job_id,origin_conversation_id,linked_at) VALUES(?,?,?,?)", (project_id, str(job.job_id), key, now))
                run_id = str(job.job_id)
            connection.executemany(
                """INSERT INTO conversation_messages
                (id, conversation_id, role, text, created_at, reply_to, research_run_id, reused)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    (user_id, key, "user", message.text, now, prior[0]["id"] if prior else None, None, False),
                    (assistant_id, key, "assistant", resolution.clarification or reused, now, user_id, run_id, bool(reused)),
                ],
            )
            if resolution.active != stored_subjects:
                self.store.set_subjects(connection, key, resolution.active)
            if message.use_memory:
                self.context_assembler.rebuild(connection, key, automatic=True)
            title = conversation["title"]
            if not prior and title == "New conversation":
                title = _automatic_title(message.text)
            connection.execute(
                "UPDATE conversations SET title = ?, updated_at = ?, revision = revision + 1 WHERE id = ?",
                (title, now, key),
            )
        return self.get(conversation_id)

    @staticmethod
    def _verified_summary(job: ResearchJob | None, request: ResearchRequest) -> str | None:
        if job is None or job.status not in {ResearchStatus.COMPLETED, ResearchStatus.PARTIAL}:
            return None
        result = job.result
        if result is None or result.evidence is None:
            return None
        # Explicit replay of the same question. It preserves the original evidence date.
        verified = [
            finding for finding in result.evidence.assessments
            if finding.status in {EvidenceStatus.VERIFIED, EvidenceStatus.CORROBORATED}
            and not _is_instruction_like(finding.claim)
            and not any(_is_instruction_like(excerpt) for excerpt in finding.excerpts)
        ]
        summary = fallback_answer(request, result.sources, EvidenceReport(assessments=verified))
        if not summary:
            return None
        return f"Reused directly verified evidence from {job.updated_at.date().isoformat()}. No fresh search was run.\n\n{summary}"
