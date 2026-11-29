from uuid import UUID

from fastapi import APIRouter, HTTPException

from app.models.workflows import CreateWorkflow, WorkflowStatus
from app.services.workflows import WorkflowService


def workflow_router(service: WorkflowService | None = None) -> APIRouter:
    service = service or WorkflowService()
    router = APIRouter(prefix="/v1/workflows", tags=["workflows"])

    @router.get("/templates")
    def templates(): return service.templates()

    @router.post("", status_code=201)
    def create(body: CreateWorkflow): return service.create(body)[0]

    @router.get("")
    def list_runs(project_id: UUID | None = None): return service.store.list_runs(project_id)

    @router.get("/{workflow_id}")
    def get(workflow_id: UUID):
        try:
            run, tasks, output = service.get(workflow_id)
            return {"run": run, "tasks": tasks, "output": output}
        except KeyError: raise HTTPException(404, "Workflow not found.") from None

    @router.post("/{workflow_id}/start")
    def start(workflow_id: UUID):
        try: return service.start(workflow_id)
        except KeyError: raise HTTPException(404, "Workflow not found.") from None

    @router.post("/{workflow_id}/pause")
    def pause(workflow_id: UUID): return service.pause(workflow_id)

    @router.post("/{workflow_id}/resume")
    def resume(workflow_id: UUID): return service.resume(workflow_id)

    @router.post("/{workflow_id}/cancel")
    def cancel(workflow_id: UUID): return service.cancel(workflow_id)

    @router.get("/{workflow_id}/output")
    def output(workflow_id: UUID): return service.output(workflow_id)

    return router
