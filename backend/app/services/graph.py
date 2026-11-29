from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime
from uuid import UUID, uuid4, uuid5

from app.models.evidence import EvidenceStatus
from app.models.graph import Claim, ClaimStatus, Contradiction, CoverageRecord, EvidenceAudit, EvidenceEdge, Entity, EntityAlias, RelationshipAssertion, SourceLineage, VerificationRecord
from app.evidence import _is_instruction_like
from app.models.research import ResearchResult, WorkflowResearchScope
from app.storage.graph import GraphStore


class GraphService:
    """Evidence graph facade; research remains the sole source of retrieval and synthesis."""

    def __init__(self, store: GraphStore | None = None) -> None:
        self.store = store or GraphStore()

    @staticmethod
    def _source_id(source) -> str:
        return source.source_id or hashlib.sha256(str(source.url).encode()).hexdigest()[:16]

    @staticmethod
    def _dependency_group(source) -> str:
        body = (source.extracted_text or source.snippet or "").strip().lower()
        return hashlib.sha256(re.sub(r"\s+", " ", body).encode()).hexdigest()[:16]

    def ingest_research(self, result: ResearchResult, *, project_id: UUID | None = None, job_id: UUID | None = None,
                        conversation_id: UUID | None = None, workflow: WorkflowResearchScope | None = None) -> EvidenceAudit:
        evidence = result.evidence
        if evidence is None:
            return EvidenceAudit(unresolved_gaps=["No evidence report was produced."])
        sources = {self._source_id(s): s for s in result.sources}
        citation_count = 0
        valid_count = 0
        unsupported: list[str] = []
        claims: list[Claim] = []
        for assessment in evidence.assessments:
            if (assessment.status not in {EvidenceStatus.VERIFIED, EvidenceStatus.CORROBORATED}
                    or not assessment.direct_support or _is_instruction_like(assessment.claim)):
                continue
            matches = {}
            for reference in assessment.sources:
                source = sources.get(self._source_id(reference))
                if not source or source.url != reference.url:
                    continue
                for excerpt in assessment.excerpts:
                    if excerpt.strip() and excerpt in (source.extracted_text or "") and not _is_instruction_like(excerpt):
                        matches[(self._source_id(source), excerpt)] = source
            citation_count += len(assessment.sources)
            if not matches:
                unsupported.append(assessment.claim)
                continue
            status = ClaimStatus.VERIFIED if assessment.status is EvidenceStatus.VERIFIED else ClaimStatus.CORROBORATED
            claim = Claim(id=uuid4(), project_id=project_id, text=assessment.claim, status=status, confidence=1.0 if status is ClaimStatus.VERIFIED else .8, recorded_at=datetime.now(UTC), provenance="retrieved_evidence", origin_job_id=job_id, origin_conversation_id=conversation_id, revision=1)
            claim, _ = self.store.upsert_claim(claim)
            claims.append(claim)
            for (source_id, excerpt), source in matches.items():
                group = self._dependency_group(source)
                self.store.add_lineage(SourceLineage(source_id=source_id, source_url=source.url, dependency_group=group, dependency_kind="repeated_evidence" if any(x.dependency_group == group for x in self.store.lineage()) else "independent"))
                locator = None
                for page in source.pages:
                    if excerpt in page.text:
                        locator = f"page {page.page_number}"
                        break
                self.store.add_edge(EvidenceEdge(
                    id=uuid5(job_id, f"{claim.id}:{source_id}:{excerpt}") if job_id else uuid4(),
                    claim_id=claim.id, source_id=source_id, source_url=source.url, excerpt=excerpt,
                    locator=locator, dependency_group=group, origin_job_id=job_id, origin_conversation_id=conversation_id,
                    retrieved_at=source.retrieved_at, project_id=project_id, workflow_id=workflow.workflow_id if workflow else None,
                    workflow_task_id=workflow.task_id if workflow else None, worker_role=workflow.role if workflow else None,
                ))
                valid_count += 1
        # Conservative contradiction signal: opposite negation over shared meaningful terms.
        for i, first in enumerate(claims):
            for second in claims[i + 1:]:
                a = set(re.findall(r"[a-z0-9]{4,}", first.text.lower()))
                b = set(re.findall(r"[a-z0-9]{4,}", second.text.lower()))
                opposite = (" not " in f" {first.text.lower()} ") != (" not " in f" {second.text.lower()} ")
                if len(a & b) >= 2 and opposite:
                    item = Contradiction(id=uuid5(job_id, f"{first.id}:{second.id}") if job_id else uuid4(), project_id=project_id, claim_a=first.id, claim_b=second.id, explanation="Claims share key terms but differ by negation; verify the original sources.", created_at=datetime.now(UTC))
                    self.store.add_contradiction(item)
        terms = [x for x in re.findall(r"[a-z0-9]{4,}", result.task_name or "")]
        covered = [t for t in terms if any(t in c.text.lower() for c in claims)]
        gaps = [t for t in terms if t not in covered]
        if result.task_name:
            self.store.add_coverage(CoverageRecord(id=uuid5(job_id, "coverage") if job_id else uuid4(), project_id=project_id, question=result.task_name, expected_topics=terms, covered_topics=covered, gaps=gaps, created_at=datetime.now(UTC)))
        return EvidenceAudit(citation_count=citation_count, valid_citation_count=valid_count, unsupported_claims=unsupported, unresolved_gaps=evidence.unresolved, contradictions=self.store.contradictions(project_id))

    def claims(self, project_id: UUID | None = None): return self.store.list_claims(project_id)
    def claim(self, claim_id: UUID): return self.store.get_claim(claim_id)
    def edges(self, claim_id: UUID | None = None): return self.store.edges(claim_id)
    def revisions(self, claim_id: UUID): return self.store.revisions(claim_id)
    def lineage(self): return self.store.lineage()
    def contradictions(self, project_id: UUID | None = None): return self.store.contradictions(project_id)
    def coverage(self, project_id: UUID | None = None): return self.store.coverage(project_id)

    def audit(self, project_id: UUID | None = None) -> EvidenceAudit:
        claims = self.claims(project_id)
        edges = [e for c in claims for e in self.edges(c.id)]
        return EvidenceAudit(citation_count=len(edges), valid_citation_count=sum(1 for e in edges if e.excerpt), unsupported_claims=[c.text for c in claims if c.status not in {ClaimStatus.VERIFIED, ClaimStatus.CORROBORATED}], contradictions=self.contradictions(project_id), unresolved_gaps=[g for x in self.coverage(project_id) for g in x.gaps])

    def create_entity(self, name: str, entity_type: str, project_id: UUID | None = None):
        return self.store.add_entity(Entity(id=uuid4(), project_id=project_id, name=name, entity_type=entity_type, confidence=.5))

    def add_alias(self, entity_id: UUID, alias: str):
        return self.store.add_alias(EntityAlias(id=uuid4(), entity_id=entity_id, alias=alias, confidence=.5, status="ambiguous"))

    def create_relationship(self, relationship: RelationshipAssertion):
        if not relationship.evidence_edge_ids:
            raise ValueError("A relationship requires at least one evidence edge.")
        known = {e.id for e in self.edges()}
        if not set(relationship.evidence_edge_ids) <= known:
            raise ValueError("Relationship evidence edge was not found.")
        return self.store.add_relationship(relationship)
