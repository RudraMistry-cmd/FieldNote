"""SQLite schema and connection helper for durable project workspaces."""

from contextlib import contextmanager
from sqlite3 import Connection
from typing import Iterator

from app.storage.research_jobs import SqliteResearchJobStore

PROJECT_SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    instructions TEXT NOT NULL DEFAULT '',
    archived INTEGER NOT NULL DEFAULT 0 CHECK (archived IN (0, 1)),
    deleted INTEGER NOT NULL DEFAULT 0 CHECK (deleted IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    revision INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS project_conversations (
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    provenance TEXT NOT NULL,
    attached_at TEXT NOT NULL,
    PRIMARY KEY (project_id, conversation_id)
);
CREATE TABLE IF NOT EXISTS project_research_runs (
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    job_id TEXT NOT NULL REFERENCES research_jobs(job_id) ON DELETE CASCADE,
    origin_conversation_id TEXT REFERENCES conversations(id) ON DELETE SET NULL,
    linked_at TEXT NOT NULL,
    PRIMARY KEY (project_id, job_id)
);
CREATE TABLE IF NOT EXISTS project_sources (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    source_id TEXT NOT NULL,
    url TEXT NOT NULL,
    title TEXT NOT NULL,
    domain TEXT NOT NULL,
    excerpt TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    pinned_at TEXT NOT NULL,
    UNIQUE(project_id, source_id)
);
CREATE TABLE IF NOT EXISTS project_findings (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    claim TEXT NOT NULL,
    status TEXT NOT NULL,
    source_ids_json TEXT NOT NULL DEFAULT '[]',
    excerpts_json TEXT NOT NULL DEFAULT '[]',
    provenance TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS project_notes (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    text TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    revision INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS project_memory (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    text TEXT NOT NULL,
    provenance TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS project_conversions (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    selected_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_projects_updated ON projects(updated_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_project_conversations_project ON project_conversations(project_id);
CREATE INDEX IF NOT EXISTS idx_project_runs_project ON project_research_runs(project_id);
INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (4, CURRENT_TIMESTAMP);
"""


class ProjectStore:
    """Own project tables while reusing the research database and job store."""

    def __init__(self, jobs: SqliteResearchJobStore) -> None:
        self.jobs = jobs
        self.ensure_schema()

    def ensure_schema(self) -> None:
        with self.jobs._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(conversations)")}
            if columns and "project_id" not in columns:
                connection.execute("ALTER TABLE conversations ADD COLUMN project_id TEXT REFERENCES projects(id) ON DELETE SET NULL")
            connection.executescript(PROJECT_SCHEMA)
            connection.commit()

    @contextmanager
    def connection(self, *, write: bool = False) -> Iterator[Connection]:
        with self.jobs._connection() as connection:
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield connection
            connection.commit()
