from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID, uuid4, uuid5

from app.models.workflows import TaskAttempt, WorkflowOutput, WorkflowRun, WorkflowTask
from app.storage.config import database_path


class WorkflowStore:
    def __init__(self, path: Path | None = None):
        self.path = Path(path or database_path()); self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS workflow_runs(id TEXT PRIMARY KEY, project_id TEXT, payload TEXT NOT NULL, status TEXT NOT NULL, revision INTEGER NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS workflow_tasks(id TEXT PRIMARY KEY, workflow_id TEXT NOT NULL, payload TEXT NOT NULL, status TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS workflow_attempts(id TEXT PRIMARY KEY, task_id TEXT NOT NULL, payload TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS workflow_outputs(id TEXT PRIMARY KEY, workflow_id TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS idx_workflow_project ON workflow_runs(project_id, created_at DESC);
            """)

    def _connect(self):
        c = sqlite3.connect(self.path, timeout=15, isolation_level=None); c.row_factory = sqlite3.Row; c.execute("PRAGMA foreign_keys=ON"); return c
    @contextmanager
    def _connection(self):
        c = self._connect()
        try: yield c
        finally: c.close()

    @staticmethod
    def _require_project(c: sqlite3.Connection, project_id: UUID | None) -> None:
        if project_id and not c.execute("SELECT 1 FROM projects WHERE id=? AND deleted=0", (str(project_id),)).fetchone():
            raise KeyError("Project not found.")

    def create(self, run: WorkflowRun, tasks: list[WorkflowTask]) -> None:
        with self._connection() as c:
            c.execute("BEGIN IMMEDIATE")
            self._require_project(c, run.project_id)
            c.execute("INSERT INTO workflow_runs VALUES(?,?,?,?,?,?)",
                      (str(run.id), str(run.project_id) if run.project_id else None, run.model_dump_json(),
                       run.status.value, run.revision, run.created_at.isoformat()))
            c.executemany("INSERT INTO workflow_tasks VALUES(?,?,?,?)",
                          [(str(task.id), str(run.id), task.model_dump_json(), task.status.value) for task in tasks])
            c.commit()

    def save_run(self, run: WorkflowRun):
        with self._connection() as c:
            changed = c.execute("UPDATE workflow_runs SET payload=?, status=?, revision=? WHERE id=? AND revision=?",
                                (run.model_dump_json(), run.status.value, run.revision, str(run.id), run.revision - 1))
            if not changed.rowcount:
                raise KeyError("Workflow changed or was deleted.")
        return run
    def get_run(self, workflow_id: UUID):
        with self._connection() as c:
            row = c.execute("SELECT payload FROM workflow_runs WHERE id=?", (str(workflow_id),)).fetchone()
            if row:
                run = WorkflowRun.model_validate_json(row["payload"])
                self._require_project(c, run.project_id)
                return run
        return None
    def list_runs(self, project_id: UUID | None = None):
        with self._connection() as c:
            self._require_project(c, project_id)
            rows = c.execute("SELECT payload FROM workflow_runs WHERE project_id IS ? ORDER BY created_at DESC", (str(project_id) if project_id else None,)).fetchall()
        return [WorkflowRun.model_validate_json(r['payload']) for r in rows]

    def running(self) -> list[WorkflowRun]:
        with self._connection() as c:
            rows = c.execute("SELECT payload FROM workflow_runs WHERE status='running' ORDER BY created_at, id").fetchall()
        return [WorkflowRun.model_validate_json(row["payload"]) for row in rows]

    def save_task(self, task: WorkflowTask) -> WorkflowTask:
        with self._connection() as c:
            c.execute("BEGIN IMMEDIATE")
            row = c.execute("SELECT payload FROM workflow_tasks WHERE id=?", (str(task.id),)).fetchone()
            if not row:
                raise KeyError("Workflow task no longer exists.")
            previous = WorkflowTask.model_validate_json(row["payload"])
            if previous.revision != task.revision - 1:
                raise KeyError("Workflow task changed.")
            c.execute("UPDATE workflow_tasks SET payload=?,status=? WHERE id=?", (task.model_dump_json(), task.status.value, str(task.id)))
            if task.research_job_id and previous.status != task.status:
                item = TaskAttempt(id=uuid4(), task_id=task.id, attempt=1, status=task.status,
                                   diagnostic=task.diagnostic.code if task.diagnostic else None)
                c.execute("INSERT INTO workflow_attempts VALUES(?,?,?)", (str(item.id), str(task.id), item.model_dump_json()))
            c.commit()
        return task
    def tasks(self, workflow_id: UUID):
        with self._connection() as c: rows = c.execute("SELECT payload FROM workflow_tasks WHERE workflow_id=? ORDER BY rowid", (str(workflow_id),)).fetchall()
        return [WorkflowTask.model_validate_json(r['payload']) for r in rows]
    def save_tasks(self, tasks):
        for task in tasks: self.save_task(task)
    def save_output(self, output: WorkflowOutput):
        with self._connection() as c: c.execute("INSERT OR REPLACE INTO workflow_outputs VALUES(?,?,?,?)", (str(output.id), str(output.workflow_id), output.model_dump_json(), output.created_at.isoformat()))
        return output
    def output(self, workflow_id: UUID):
        with self._connection() as c: row = c.execute("SELECT payload FROM workflow_outputs WHERE workflow_id=? ORDER BY created_at DESC LIMIT 1", (str(workflow_id),)).fetchone()
        return WorkflowOutput.model_validate_json(row['payload']) if row else None
    def delete_project(self, project_id: UUID):
        with self._connection() as c:
            c.execute("BEGIN IMMEDIATE")
            ids = [r['id'] for r in c.execute("SELECT id FROM workflow_runs WHERE project_id=?", (str(project_id),)).fetchall()]
            for item in ids:
                for row in c.execute("SELECT payload FROM workflow_tasks WHERE workflow_id=?", (item,)).fetchall():
                    task = WorkflowTask.model_validate_json(row["payload"])
                    job_id = task.research_job_id or uuid5(task.workflow_id, str(task.id))
                    c.execute("DELETE FROM research_jobs WHERE job_id=?", (str(job_id),))
                    c.execute("DELETE FROM graph_workflow_origins WHERE job_id=?", (str(job_id),))
                    c.execute("DELETE FROM graph_research_ingestions WHERE job_id=?", (str(job_id),))
                    c.execute("DELETE FROM workflow_attempts WHERE task_id=?", (str(task.id),))
                c.execute("DELETE FROM workflow_tasks WHERE workflow_id=?", (item,))
                c.execute("DELETE FROM workflow_outputs WHERE workflow_id=?", (item,))
                c.execute("DELETE FROM workflow_runs WHERE id=?", (item,))
            c.commit()
