from uuid import UUID

from fastapi import APIRouter, HTTPException

from app.models.analysis import AnalysisRequest
from app.services.analysis import AnalysisService


def analysis_router(service: AnalysisService | None = None) -> APIRouter:
    service = service or AnalysisService()
    router = APIRouter(prefix="/v1/analysis", tags=["analysis"])

    @router.post("", status_code=201)
    def create(body: AnalysisRequest):
        try:
            return service.create(body)
        except ValueError as error:
            raise HTTPException(409, str(error)) from None

    @router.get("")
    def list_results(project_id: UUID | None = None): return service.store.list(project_id)

    @router.get("/artifacts/list")
    def artifacts(project_id: UUID | None = None): return service.store.artifacts(project_id)

    @router.get("/{analysis_id}")
    def get(analysis_id: UUID, project_id: UUID | None = None):
        result = service.store.get(analysis_id, project_id)
        if result is None:
            raise HTTPException(404, "Analysis not found.")
        return result

    @router.post("/{analysis_id}/replay")
    def replay(analysis_id: UUID, project_id: UUID | None = None):
        try: return service.replay(analysis_id, project_id)
        except KeyError: raise HTTPException(404, "Analysis not found.") from None
        except ValueError as exc: raise HTTPException(409, str(exc)) from None

    @router.post("/{analysis_id}/artifacts", status_code=201)
    def artifact(analysis_id: UUID, artifact_type: str = "markdown", project_id: UUID | None = None):
        result = service.store.get(analysis_id, project_id)
        if result is None: raise HTTPException(404, "Analysis not found.")
        return service.artifact(result, artifact_type)

    return router
