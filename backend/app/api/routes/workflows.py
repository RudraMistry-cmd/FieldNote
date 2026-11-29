from uuid import UUID

from fastapi import APIRouter, HTTPException

from app.models.workflows import CreateWorkflow, WorkflowStatus
from app.services.workflows import WorkflowService


def workflow_router(service: WorkflowService) -> APIRouter:
    router = APIRouter(prefix="/v1/workflows", tags=["workflows"])

    @router.get("/templates")
    def templates(): return service.templates()

    @router.post("", status_code=201)
    def create(body: CreateWorkflow): return existing(lambda: service.create(body)[0])

    def existing(action):
        try:
            return action()
        except KeyError:
            raise HTTPException(404, "Workflow or project not found.") from None

    @router.get("")
    def list_runs(project_id: UUID | None = None): return existing(lambda: service.store.list_runs(project_id))

    @router.get("/{workflow_id}")
    def get(workflow_id: UUID, project_id: UUID | None = None):
        run, tasks, output = existing(lambda: service.get(workflow_id, project_id))
        return {"run": run, "tasks": tasks, "output": output}

    @router.post("/{workflow_id}/start")
    def start(workflow_id: UUID, project_id: UUID | None = None):
        return existing(lambda: service.start(workflow_id, project_id))

    @router.post("/{workflow_id}/pause")
    def pause(workflow_id: UUID, project_id: UUID | None = None):
        return existing(lambda: service.pause(workflow_id, project_id))

    @router.post("/{workflow_id}/resume")
    def resume(workflow_id: UUID, project_id: UUID | None = None):
        return existing(lambda: service.resume(workflow_id, project_id))

    @router.post("/{workflow_id}/cancel")
    def cancel(workflow_id: UUID, project_id: UUID | None = None):
        return existing(lambda: service.cancel(workflow_id, project_id))

    @router.get("/{workflow_id}/output")
    def output(workflow_id: UUID, project_id: UUID | None = None):
        return existing(lambda: service.output(workflow_id, project_id))

    return router
