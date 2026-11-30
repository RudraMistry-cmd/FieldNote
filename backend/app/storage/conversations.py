"""Conversation persistence over the same SQLite queue used by research."""

from contextlib import contextmanager
from sqlite3 import Connection
from typing import Iterator
from uuid import UUID

from app.models.research import ResearchJob
from app.storage.research_jobs import SqliteResearchJobStore
from app.subjects import ResearchSubject

CONVERSATION_SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    archived INTEGER NOT NULL DEFAULT 0,
    deleted INTEGER NOT NULL DEFAULT 0,
    revision INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS conversation_messages (
    sequence INTEGER PRIMARY KEY,
    id TEXT UNIQUE NOT NULL,
    conversation_id TEXT NOT NULL REFERENCES conversations(id),
    role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
    text TEXT,
    created_at TEXT NOT NULL,
    reply_to TEXT REFERENCES conversation_messages(id),
    research_run_id TEXT,
    reused INTEGER NOT NULL DEFAULT 0,
    revision INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_conversation_messages_order
    ON conversation_messages(conversation_id, sequence);
CREATE TABLE IF NOT EXISTS conversation_subjects (
    conversation_id TEXT NOT NULL REFERENCES conversations(id),
    position INTEGER NOT NULL,
    label TEXT NOT NULL,
    origin_message_id TEXT NOT NULL REFERENCES conversation_messages(id),
    PRIMARY KEY (conversation_id, position)
);
CREATE TABLE IF NOT EXISTS conversation_summaries (
    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    revision INTEGER NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (conversation_id, revision)
);
INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (3, CURRENT_TIMESTAMP);
INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (7, CURRENT_TIMESTAMP);
INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (8, CURRENT_TIMESTAMP);
"""


class ConversationStore:
    def __init__(self, jobs: SqliteResearchJobStore) -> None:
        self.jobs = jobs
        with self.jobs._connection() as connection:
            connection.executescript("BEGIN IMMEDIATE;\n" + CONVERSATION_SCHEMA + "\nCOMMIT;")

    @contextmanager
    def connection(self, *, write: bool = False) -> Iterator[Connection]:
        with self.jobs._connection() as connection:
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield connection
            connection.commit()

    def enqueue(self, connection: Connection, job: ResearchJob) -> None:
        self.jobs._write_job(connection, job)

    def subjects(self, connection: Connection, conversation_id: str) -> tuple[ResearchSubject, ...]:
        rows = connection.execute(
            "SELECT label, origin_message_id FROM conversation_subjects WHERE conversation_id=? ORDER BY position",
            (conversation_id,),
        ).fetchall()
        return tuple(ResearchSubject.model_validate(dict(row)) for row in rows)

    def set_subjects(self, connection: Connection, conversation_id: str, subjects: tuple[ResearchSubject, ...]) -> None:
        connection.execute("DELETE FROM conversation_subjects WHERE conversation_id=?", (conversation_id,))
        connection.executemany(
            "INSERT INTO conversation_subjects(conversation_id,position,label,origin_message_id) VALUES(?,?,?,?)",
            [(conversation_id, position, subject.label, str(subject.origin_message_id))
             for position, subject in enumerate(subjects)],
        )

    def get_job(self, connection: Connection, job_id: str | UUID) -> ResearchJob | None:
        row = connection.execute(
            "SELECT * FROM research_jobs WHERE job_id = ?", (str(job_id),),
        ).fetchone()
        return self.jobs._decode(row) if row else None
