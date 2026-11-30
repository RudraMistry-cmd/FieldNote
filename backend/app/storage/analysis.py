from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from app.models.analysis import AnalysisRecipe, AnalysisResult, KnowledgeArtifact
from app.storage.config import database_path


class AnalysisStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path or database_path())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS analysis_results(
              id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, project_id TEXT,
              status TEXT NOT NULL, values_json TEXT NOT NULL, citations_json TEXT NOT NULL,
              limitations_json TEXT NOT NULL, assumptions_json TEXT NOT NULL, recipe_json TEXT NOT NULL,
              created_at TEXT NOT NULL, revision INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS analysis_artifacts(
              id TEXT PRIMARY KEY, project_id TEXT, title TEXT NOT NULL, artifact_type TEXT NOT NULL,
              content TEXT NOT NULL, source_claim_ids TEXT NOT NULL, limitations TEXT NOT NULL, revision INTEGER NOT NULL);
            CREATE INDEX IF NOT EXISTS idx_analysis_project ON analysis_results(project_id, created_at DESC);
            """)

    def _connect(self):
        c = sqlite3.connect(self.path, timeout=15, isolation_level=None)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        return c

    @contextmanager
    def _connection(self):
        c = self._connect()
        try: yield c
        finally: c.close()

    def save(self, result: AnalysisResult) -> AnalysisResult:
        with self._connection() as c:
            c.execute("INSERT OR REPLACE INTO analysis_results VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", (str(result.id), result.kind.value, result.title, str(result.project_id) if result.project_id else None, result.status, json.dumps(result.values, default=str), json.dumps([str(x) for x in result.citations]), json.dumps(result.limitations), json.dumps(result.assumptions), result.recipe.model_dump_json(), result.created_at.isoformat(), result.revision))
        return result

    def list(self, project_id: UUID | None = None) -> list[AnalysisResult]:
        with self._connection() as c: rows = c.execute("SELECT * FROM analysis_results WHERE project_id IS ? ORDER BY created_at DESC", (str(project_id) if project_id else None,)).fetchall()
        return [self._result(row) for row in rows]

    @staticmethod
    def _result(row: sqlite3.Row) -> AnalysisResult:
        return AnalysisResult(
            id=row["id"], kind=row["kind"], title=row["title"], project_id=row["project_id"], status=row["status"],
            values=json.loads(row["values_json"]), citations=json.loads(row["citations_json"]),
            limitations=json.loads(row["limitations_json"]), assumptions=json.loads(row["assumptions_json"]),
            recipe=AnalysisRecipe.model_validate_json(row["recipe_json"]), created_at=datetime.fromisoformat(row["created_at"]),
            revision=row["revision"],
        )

    def get(self, analysis_id: UUID, project_id: UUID | None = None) -> AnalysisResult | None:
        with self._connection() as c:
            row = c.execute("SELECT * FROM analysis_results WHERE id=? AND project_id IS ?",
                            (str(analysis_id), str(project_id) if project_id else None)).fetchone()
        return self._result(row) if row else None

    def save_artifact(self, artifact: KnowledgeArtifact) -> KnowledgeArtifact:
        with self._connection() as c: c.execute("INSERT OR REPLACE INTO analysis_artifacts VALUES(?,?,?,?,?,?,?,?)", (str(artifact.id), str(artifact.project_id) if artifact.project_id else None, artifact.title, artifact.artifact_type, artifact.content, json.dumps([str(x) for x in artifact.source_claim_ids]), json.dumps(artifact.limitations), artifact.revision))
        return artifact

    def artifacts(self, project_id: UUID | None = None) -> list[KnowledgeArtifact]:
        with self._connection() as c: rows = c.execute("SELECT * FROM analysis_artifacts WHERE project_id IS ? ORDER BY rowid DESC", (str(project_id) if project_id else None,)).fetchall()
        return [KnowledgeArtifact(id=UUID(r['id']), project_id=UUID(r['project_id']) if r['project_id'] else None, title=r['title'], artifact_type=r['artifact_type'], content=r['content'], source_claim_ids=[UUID(x) for x in json.loads(r['source_claim_ids'])], limitations=json.loads(r['limitations']), revision=r['revision']) for r in rows]

    def delete_project(self, project_id: UUID) -> None:
        with self._connection() as c:
            c.execute("DELETE FROM analysis_results WHERE project_id=?", (str(project_id),))
            c.execute("DELETE FROM analysis_artifacts WHERE project_id=?", (str(project_id),))
