from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from app.models.graph import (
    Claim, ClaimRevision, ClaimStatus, Contradiction, CoverageRecord, Entity,
    EntityAlias, EvidenceAudit, EvidenceEdge, EvidenceRelation, RelationshipAssertion,
    SourceLineage, VerificationRecord,
)
from app.storage.config import database_path


def _now() -> datetime:
    return datetime.now(UTC)


class GraphStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path or database_path())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        c = sqlite3.connect(self.path, timeout=15, isolation_level=None)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        return c

    @contextmanager
    def _connection(self):
        c = self._connect()
        try:
            yield c
        finally:
            c.close()

    def _initialize(self) -> None:
        with self._connection() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS schema_migrations(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS graph_claims(
              id TEXT PRIMARY KEY, project_id TEXT, claim_key TEXT NOT NULL, text TEXT NOT NULL,
              status TEXT NOT NULL, confidence REAL NOT NULL, recorded_at TEXT NOT NULL,
              valid_from TEXT, valid_to TEXT, provenance TEXT NOT NULL, origin_job_id TEXT,
              origin_conversation_id TEXT, revision INTEGER NOT NULL, visibility TEXT NOT NULL,
              created_at TEXT NOT NULL, updated_at TEXT NOT NULL, UNIQUE(project_id, claim_key));
            CREATE TABLE IF NOT EXISTS graph_claim_revisions(
              id TEXT PRIMARY KEY, claim_id TEXT NOT NULL REFERENCES graph_claims(id) ON DELETE CASCADE,
              revision INTEGER NOT NULL, text TEXT NOT NULL, status TEXT NOT NULL, confidence REAL NOT NULL,
              recorded_at TEXT NOT NULL, valid_from TEXT, valid_to TEXT, provenance TEXT NOT NULL,
              created_at TEXT NOT NULL, UNIQUE(claim_id, revision));
            CREATE TABLE IF NOT EXISTS graph_evidence_edges(
              id TEXT PRIMARY KEY, claim_id TEXT NOT NULL REFERENCES graph_claims(id) ON DELETE CASCADE,
              source_id TEXT NOT NULL, source_url TEXT NOT NULL, excerpt TEXT NOT NULL, locator TEXT,
              relation TEXT NOT NULL, dependency_group TEXT, origin_job_id TEXT, origin_conversation_id TEXT,
              retrieved_at TEXT);
            CREATE TABLE IF NOT EXISTS graph_lineage(
              source_id TEXT PRIMARY KEY, source_url TEXT NOT NULL, dependency_group TEXT NOT NULL,
              dependency_kind TEXT NOT NULL, parent_source_id TEXT, parent_url TEXT);
            CREATE TABLE IF NOT EXISTS graph_contradictions(
              id TEXT PRIMARY KEY, project_id TEXT, claim_a TEXT NOT NULL, claim_b TEXT NOT NULL,
              explanation TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS graph_verifications(
              id TEXT PRIMARY KEY, claim_id TEXT NOT NULL REFERENCES graph_claims(id) ON DELETE CASCADE,
              check_type TEXT NOT NULL, passed INTEGER NOT NULL, details TEXT NOT NULL, checked_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS graph_coverage(
              id TEXT PRIMARY KEY, project_id TEXT, question TEXT NOT NULL, expected_topics TEXT NOT NULL,
              covered_topics TEXT NOT NULL, gaps TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS graph_entities(
              id TEXT PRIMARY KEY, project_id TEXT, name TEXT NOT NULL, entity_type TEXT NOT NULL,
              confidence REAL NOT NULL, status TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS graph_aliases(
              id TEXT PRIMARY KEY, entity_id TEXT NOT NULL REFERENCES graph_entities(id) ON DELETE CASCADE,
              alias TEXT NOT NULL, confidence REAL NOT NULL, status TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS graph_relationships(
              id TEXT PRIMARY KEY, project_id TEXT, subject_id TEXT NOT NULL, predicate TEXT NOT NULL,
              object_id TEXT NOT NULL, evidence_edge_ids TEXT NOT NULL, status TEXT NOT NULL, confidence REAL NOT NULL);
            CREATE INDEX IF NOT EXISTS idx_graph_claim_project ON graph_claims(project_id, updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_graph_edges_claim ON graph_evidence_edges(claim_id);
            CREATE INDEX IF NOT EXISTS idx_graph_edges_job ON graph_evidence_edges(origin_job_id);
            CREATE TABLE IF NOT EXISTS graph_workflow_origins(
              job_id TEXT PRIMARY KEY, workflow_id TEXT NOT NULL, task_id TEXT NOT NULL,
              worker_role TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS graph_research_ingestions(job_id TEXT PRIMARY KEY);
            INSERT OR IGNORE INTO schema_migrations VALUES(5, CURRENT_TIMESTAMP);
            INSERT OR IGNORE INTO schema_migrations VALUES(6, CURRENT_TIMESTAMP);
            """)

    @staticmethod
    def _dt(value: str | None) -> datetime | None:
        return datetime.fromisoformat(value) if value else None

    def upsert_claim(self, claim: Claim) -> tuple[Claim, bool]:
        now = _now().isoformat()
        with self._connection() as c:
            c.execute("BEGIN IMMEDIATE")
            self._require_retained_project(c, claim.project_id)
            row = c.execute("SELECT * FROM graph_claims WHERE project_id IS ? AND claim_key=?", (str(claim.project_id) if claim.project_id else None, claim.text.casefold().strip())).fetchone()
            if row:
                if row['text'] == claim.text and row['status'] == claim.status.value and abs(row['confidence'] - claim.confidence) < .0001:
                    return self._claim(row), False
                revision = int(row['revision']) + 1
                c.execute("UPDATE graph_claims SET text=?,status=?,confidence=?,recorded_at=?,valid_from=?,valid_to=?,provenance=?,revision=?,updated_at=? WHERE id=?", (claim.text, claim.status.value, claim.confidence, claim.recorded_at.isoformat(), claim.valid_from.isoformat() if claim.valid_from else None, claim.valid_to.isoformat() if claim.valid_to else None, claim.provenance, revision, now, row['id']))
                c.execute("INSERT INTO graph_claim_revisions VALUES(?,?,?,?,?,?,?,?,?,?,?)", (str(uuid4()), row['id'], revision, claim.text, claim.status.value, claim.confidence, claim.recorded_at.isoformat(), claim.valid_from.isoformat() if claim.valid_from else None, claim.valid_to.isoformat() if claim.valid_to else None, claim.provenance, now))
                updated = self._claim(c.execute("SELECT * FROM graph_claims WHERE id=?", (row['id'],)).fetchone())
                c.commit()
                return updated, True
            c.execute("INSERT INTO graph_claims VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (str(claim.id), str(claim.project_id) if claim.project_id else None, claim.text.casefold().strip(), claim.text, claim.status.value, claim.confidence, claim.recorded_at.isoformat(), claim.valid_from.isoformat() if claim.valid_from else None, claim.valid_to.isoformat() if claim.valid_to else None, claim.provenance, str(claim.origin_job_id) if claim.origin_job_id else None, str(claim.origin_conversation_id) if claim.origin_conversation_id else None, 1, claim.visibility, now, now))
            c.execute("INSERT INTO graph_claim_revisions VALUES(?,?,?,?,?,?,?,?,?,?,?)", (str(uuid4()), str(claim.id), 1, claim.text, claim.status.value, claim.confidence, claim.recorded_at.isoformat(), claim.valid_from.isoformat() if claim.valid_from else None, claim.valid_to.isoformat() if claim.valid_to else None, claim.provenance, now))
            c.commit()
            return claim, True

    @staticmethod
    def _claim(r: sqlite3.Row) -> Claim:
        return Claim(id=UUID(r['id']), project_id=UUID(r['project_id']) if r['project_id'] else None, text=r['text'], status=r['status'], confidence=r['confidence'], recorded_at=datetime.fromisoformat(r['recorded_at']), valid_from=GraphStore._dt(r['valid_from']), valid_to=GraphStore._dt(r['valid_to']), provenance=r['provenance'], origin_job_id=UUID(r['origin_job_id']) if r['origin_job_id'] else None, origin_conversation_id=UUID(r['origin_conversation_id']) if r['origin_conversation_id'] else None, revision=r['revision'], visibility=r['visibility'])

    def add_edge(self, edge: EvidenceEdge) -> None:
        with self._connection() as c:
            c.execute("BEGIN IMMEDIATE")
            self._require_retained_project(c, edge.project_id)
            c.execute("INSERT OR IGNORE INTO graph_evidence_edges VALUES(?,?,?,?,?,?,?,?,?,?,?)", (str(edge.id), str(edge.claim_id), edge.source_id, str(edge.source_url), edge.excerpt, edge.locator, edge.relation.value, edge.dependency_group, str(edge.origin_job_id) if edge.origin_job_id else None, str(edge.origin_conversation_id) if edge.origin_conversation_id else None, edge.retrieved_at.isoformat() if edge.retrieved_at else None,))
            if edge.origin_job_id and edge.workflow_id and edge.workflow_task_id and edge.worker_role:
                c.execute("INSERT OR IGNORE INTO graph_workflow_origins VALUES(?,?,?,?)",
                          (str(edge.origin_job_id), str(edge.workflow_id), str(edge.workflow_task_id), edge.worker_role))
            c.commit()

    @staticmethod
    def _require_retained_project(c: sqlite3.Connection, project_id: UUID | None) -> None:
        if project_id and c.execute("SELECT 1 FROM sqlite_master WHERE name='projects'").fetchone():
            if c.execute("SELECT 1 FROM projects WHERE id=? AND deleted=1", (str(project_id),)).fetchone():
                raise KeyError("Evidence project was deleted.")

    def ingested(self, job_id: UUID) -> bool:
        with self._connection() as c:
            return c.execute("SELECT 1 FROM graph_research_ingestions WHERE job_id=?", (str(job_id),)).fetchone() is not None

    def mark_ingested(self, job_id: UUID, project_id: UUID | None) -> None:
        with self._connection() as c:
            c.execute("BEGIN IMMEDIATE")
            self._require_retained_project(c, project_id)
            c.execute("INSERT OR IGNORE INTO graph_research_ingestions VALUES(?)", (str(job_id),))
            c.commit()

    def add_lineage(self, lineage: SourceLineage) -> None:
        with self._connection() as c:
            c.execute("INSERT OR REPLACE INTO graph_lineage VALUES(?,?,?,?,?,?)", (lineage.source_id, str(lineage.source_url), lineage.dependency_group, lineage.dependency_kind, lineage.parent_source_id, str(lineage.parent_url) if lineage.parent_url else None))

    def list_claims(self, project_id: UUID | None = None) -> list[Claim]:
        with self._connection() as c:
            rows = c.execute("SELECT * FROM graph_claims WHERE project_id IS ? ORDER BY updated_at DESC", (str(project_id) if project_id else None,)).fetchall()
        return [self._claim(r) for r in rows]

    def get_claim(self, claim_id: UUID) -> Claim | None:
        with self._connection() as c:
            r = c.execute("SELECT * FROM graph_claims WHERE id=?", (str(claim_id),)).fetchone()
        return self._claim(r) if r else None

    def edges(self, claim_id: UUID | None = None, *, job_id: UUID | None = None) -> list[EvidenceEdge]:
        predicate, value = ("e.origin_job_id", job_id) if job_id else ("e.claim_id", claim_id)
        with self._connection() as c:
            rows = c.execute(f"""
                SELECT e.*, c.project_id, w.workflow_id, w.task_id AS workflow_task_id, w.worker_role
                FROM graph_evidence_edges e JOIN graph_claims c ON c.id=e.claim_id
                LEFT JOIN graph_workflow_origins w ON w.job_id=e.origin_job_id
                WHERE {predicate} IS ?
            """, (str(value) if value else None,)).fetchall()
        return [EvidenceEdge.model_validate(dict(row)) for row in rows]

    def lineage(self, project_id: UUID | None = None, *, scoped: bool = False) -> list[SourceLineage]:
        with self._connection() as c:
            rows = c.execute("""SELECT l.* FROM graph_lineage l WHERE ? = 0 OR EXISTS (
                SELECT 1 FROM graph_evidence_edges e JOIN graph_claims g ON g.id=e.claim_id
                WHERE e.source_id=l.source_id AND e.source_url=l.source_url AND g.project_id IS ?
            ) ORDER BY l.source_id""", (scoped, str(project_id) if project_id else None)).fetchall()
        return [SourceLineage(source_id=r['source_id'], source_url=r['source_url'], dependency_group=r['dependency_group'], dependency_kind=r['dependency_kind'], parent_source_id=r['parent_source_id'], parent_url=r['parent_url']) for r in rows]

    def revisions(self, claim_id: UUID) -> list[ClaimRevision]:
        with self._connection() as c: rows = c.execute("SELECT * FROM graph_claim_revisions WHERE claim_id=? ORDER BY revision", (str(claim_id),)).fetchall()
        return [ClaimRevision(id=UUID(r['id']), claim_id=UUID(r['claim_id']), revision=r['revision'], text=r['text'], status=r['status'], confidence=r['confidence'], recorded_at=datetime.fromisoformat(r['recorded_at']), valid_from=self._dt(r['valid_from']), valid_to=self._dt(r['valid_to']), provenance=r['provenance'], created_at=datetime.fromisoformat(r['created_at'])) for r in rows]

    def add_contradiction(self, item: Contradiction) -> None:
        with self._connection() as c: c.execute("INSERT OR IGNORE INTO graph_contradictions VALUES(?,?,?,?,?,?,?)", (str(item.id), str(item.project_id) if item.project_id else None, str(item.claim_a), str(item.claim_b), item.explanation, item.status, item.created_at.isoformat()))

    def contradictions(self, project_id: UUID | None = None) -> list[Contradiction]:
        with self._connection() as c: rows = c.execute("SELECT * FROM graph_contradictions WHERE project_id IS ? ORDER BY created_at DESC", (str(project_id) if project_id else None,)).fetchall()
        return [Contradiction(id=UUID(r['id']), project_id=UUID(r['project_id']) if r['project_id'] else None, claim_a=UUID(r['claim_a']), claim_b=UUID(r['claim_b']), explanation=r['explanation'], status=r['status'], created_at=datetime.fromisoformat(r['created_at'])) for r in rows]

    def add_coverage(self, item: CoverageRecord) -> None:
        with self._connection() as c:
            c.execute("BEGIN IMMEDIATE")
            self._require_retained_project(c, item.project_id)
            c.execute("INSERT OR IGNORE INTO graph_coverage VALUES(?,?,?,?,?,?,?)", (str(item.id), str(item.project_id) if item.project_id else None, item.question, json.dumps(item.expected_topics), json.dumps(item.covered_topics), json.dumps(item.gaps), item.created_at.isoformat()))
            c.commit()

    def coverage(self, project_id: UUID | None = None) -> list[CoverageRecord]:
        with self._connection() as c: rows = c.execute("SELECT * FROM graph_coverage WHERE project_id IS ? ORDER BY created_at DESC", (str(project_id) if project_id else None,)).fetchall()
        return [CoverageRecord(id=UUID(r['id']), project_id=UUID(r['project_id']) if r['project_id'] else None, question=r['question'], expected_topics=json.loads(r['expected_topics']), covered_topics=json.loads(r['covered_topics']), gaps=json.loads(r['gaps']), created_at=datetime.fromisoformat(r['created_at'])) for r in rows]

    def add_entity(self, entity: Entity) -> Entity:
        with self._connection() as c: c.execute("INSERT INTO graph_entities VALUES(?,?,?,?,?,?)", (str(entity.id), str(entity.project_id) if entity.project_id else None, entity.name, entity.entity_type, entity.confidence, entity.status))
        return entity

    def entities(self, project_id: UUID | None = None) -> list[Entity]:
        with self._connection() as c: rows = c.execute("SELECT * FROM graph_entities WHERE project_id IS ?", (str(project_id) if project_id else None,)).fetchall()
        return [Entity(id=UUID(r['id']), project_id=UUID(r['project_id']) if r['project_id'] else None, name=r['name'], entity_type=r['entity_type'], confidence=r['confidence'], status=r['status']) for r in rows]

    def add_alias(self, alias: EntityAlias) -> EntityAlias:
        with self._connection() as c: c.execute("INSERT INTO graph_aliases VALUES(?,?,?,?,?)", (str(alias.id), str(alias.entity_id), alias.alias, alias.confidence, alias.status))
        return alias

    def add_relationship(self, relationship: RelationshipAssertion) -> RelationshipAssertion:
        with self._connection() as c: c.execute("INSERT INTO graph_relationships VALUES(?,?,?,?,?,?,?,?)", (str(relationship.id), str(relationship.project_id) if relationship.project_id else None, str(relationship.subject_id), relationship.predicate, str(relationship.object_id), json.dumps([str(x) for x in relationship.evidence_edge_ids]), relationship.status, relationship.confidence))
        return relationship

    def relationships(self, project_id: UUID | None = None) -> list[RelationshipAssertion]:
        with self._connection() as c: rows = c.execute("SELECT * FROM graph_relationships WHERE project_id IS ?", (str(project_id) if project_id else None,)).fetchall()
        return [RelationshipAssertion(id=UUID(r['id']), project_id=UUID(r['project_id']) if r['project_id'] else None, subject_id=UUID(r['subject_id']), predicate=r['predicate'], object_id=UUID(r['object_id']), evidence_edge_ids=[UUID(x) for x in json.loads(r['evidence_edge_ids'])], status=r['status'], confidence=r['confidence']) for r in rows]

    def delete_project(self, project_id: UUID) -> None:
        with self._connection() as c:
            for table in ('graph_contradictions','graph_coverage','graph_relationships','graph_entities'):
                c.execute(f"DELETE FROM {table} WHERE project_id=?", (str(project_id),))
            ids = [r['id'] for r in c.execute("SELECT id FROM graph_claims WHERE project_id=?", (str(project_id),)).fetchall()]
            for claim_id in ids: c.execute("DELETE FROM graph_claims WHERE id=?", (claim_id,))
