from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from app.models.graph import CreateEntity, CreateRelationship, EvidenceAudit, RelationshipAssertion
from app.services.graph import GraphService


def graph_router(service: GraphService | None = None) -> APIRouter:
    service = service or GraphService()
    router = APIRouter(prefix="/v1/graph", tags=["evidence-graph"])

    @router.get("/claims")
    def claims(project_id: UUID | None = None):
        return service.claims(project_id)

    def scoped_claim(claim_id: UUID, project_id: UUID | None):
        item = service.claim(claim_id)
        if item is None or item.project_id != project_id:
            raise HTTPException(404, "Claim not found.")
        return item

    @router.get("/claims/{claim_id}")
    def claim(claim_id: UUID, project_id: UUID | None = None):
        item = scoped_claim(claim_id, project_id)
        return {"claim": item, "revisions": service.revisions(claim_id), "evidence": service.edges(claim_id)}

    @router.get("/claims/{claim_id}/revisions")
    def revisions(claim_id: UUID, project_id: UUID | None = None):
        scoped_claim(claim_id, project_id)
        return service.revisions(claim_id)

    @router.get("/claims/{claim_id}/evidence")
    def evidence(claim_id: UUID, project_id: UUID | None = None):
        scoped_claim(claim_id, project_id)
        return service.edges(claim_id)

    @router.get("/lineage")
    def lineage(project_id: UUID | None = None):
        return service.store.lineage(project_id, scoped=True)

    @router.get("/audits")
    def audit(project_id: UUID | None = None) -> EvidenceAudit: return service.audit(project_id)

    @router.get("/coverage")
    def coverage(project_id: UUID | None = None): return service.coverage(project_id)

    @router.get("/contradictions")
    def contradictions(project_id: UUID | None = None): return service.contradictions(project_id)

    @router.get("/gaps")
    def gaps(project_id: UUID | None = None): return [g for item in service.coverage(project_id) for g in item.gaps]

    @router.get("/entities")
    def entities(project_id: UUID | None = None): return service.store.entities(project_id)

    @router.post("/entities", status_code=201)
    def create_entity(body: CreateEntity): return service.create_entity(body.name, body.entity_type, body.project_id)

    @router.post("/relationships", status_code=201)
    def create_relationship(body: CreateRelationship):
        try:
            return service.create_relationship(RelationshipAssertion(id=__import__('uuid').uuid4(), **body.model_dump()))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None

    @router.get("/relationships")
    def relationships(project_id: UUID | None = None): return service.store.relationships(project_id)

    @router.get("/as-of")
    def as_of(at: str, project_id: UUID | None = None):
        from datetime import datetime
        when = datetime.fromisoformat(at)
        return [c for c in service.claims(project_id) if c.recorded_at <= when]

    return router
