from app.storage.research_jobs import SqliteResearchJobStore


class MonitorStore:
    def __init__(self, jobs: SqliteResearchJobStore) -> None:
        self.jobs = jobs
        with jobs._connection() as connection:
            connection.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE IF NOT EXISTS monitors (
                    id TEXT PRIMARY KEY, project_id TEXT REFERENCES projects(id) ON DELETE CASCADE,
                    payload TEXT NOT NULL, next_at TEXT NOT NULL, paused INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_monitors_due ON monitors(paused, next_at);
                CREATE TABLE IF NOT EXISTS monitor_checks (
                    id TEXT PRIMARY KEY, monitor_id TEXT NOT NULL REFERENCES monitors(id) ON DELETE CASCADE,
                    due_at TEXT NOT NULL, status TEXT NOT NULL, payload TEXT NOT NULL,
                    UNIQUE(monitor_id, due_at)
                );
                INSERT OR IGNORE INTO schema_migrations VALUES(9, CURRENT_TIMESTAMP);
                COMMIT;
            """)
