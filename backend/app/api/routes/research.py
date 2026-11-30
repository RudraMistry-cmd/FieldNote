from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.routes.conversations import conversation_router
from app.api.routes.monitors import monitor_router
from app.api.routes.workflows import workflow_router
from app.services.conversations import ConversationService
from app.storage.conversations import ConversationStore
from app.storage.monitors import MonitorStore
from app.storage.workflows import WorkflowStore
from app.services.workflows import WorkflowService
from app.services.monitors import MonitorService

from app.models.research import ResearchProgress, ResearchRequest, ResearchResult, ResearchStatus
from app.services.research_jobs import (
    ResearchJobNotFoundError,
    ResearchJobService,
    PersistentResearchJobStore,
    ResearchJobWorker,
)

router = APIRouter(prefix="/research", tags=["research"])

_research_store = PersistentResearchJobStore()
_research_job_service = ResearchJobService(store=_research_store)
_workflow_service = WorkflowService(WorkflowStore(_research_store.path), _research_job_service)
_monitor_service = MonitorService(MonitorStore(_research_store), _research_job_service)
_research_worker = ResearchJobWorker(_research_job_service, advance_workflows=_workflow_service.advance_active,
                                    advance_monitors=_monitor_service.advance)


@router.on_event("startup")
def _start_research_worker() -> None:
    """Resume queued work whenever the API process starts."""
    _research_worker.start()


@router.on_event("shutdown")
def _stop_research_worker() -> None:
    _research_worker.stop()


def get_research_job_service() -> ResearchJobService:
    return _research_job_service


class ResearchJobCreated(BaseModel):
    job_id: UUID
    status: ResearchStatus


class ResearchJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: UUID
    request: ResearchRequest
    task_name: str | None = None
    archived: bool = False
    status: ResearchStatus
    result: ResearchResult | None = None
    error: str | None = None
    progress: ResearchProgress
    created_at: datetime
    updated_at: datetime


def _response(job) -> ResearchJobResponse:
    return ResearchJobResponse(
        job_id=job.job_id,
        request=job.request,
        task_name=job.task_name,
        archived=job.archived,
        status=job.status,
        result=job.result,
        error=job.error,
        progress=job.progress,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


@router.get("", response_model=list[ResearchJobResponse])
def list_research_jobs(
    limit: int = Query(default=50, ge=1, le=100),
    include_archived: bool = Query(default=False),
    service: ResearchJobService = Depends(get_research_job_service),
) -> list[ResearchJobResponse]:
    return [_response(job) for job in service.list_jobs(limit, include_archived)]


@router.post(
    "",
    response_model=ResearchJobCreated,
    status_code=status.HTTP_201_CREATED,
)
def create_research_job(
    request: ResearchRequest,
    background: BackgroundTasks,
    service: ResearchJobService = Depends(get_research_job_service),
) -> ResearchJobCreated:
    if request.workflow is not None or request.monitor_id is not None:
        raise HTTPException(422, "Workflow and monitor jobs must use their respective APIs.")
    job = service.create_job(request)
    background.add_task(service.run_job, job.job_id)
    return ResearchJobCreated(job_id=job.job_id, status=job.status)


@router.get("/{job_id}", response_model=ResearchJobResponse)
def get_research_job(
    job_id: UUID,
    service: ResearchJobService = Depends(get_research_job_service),
) -> ResearchJobResponse:
    try:
        job = service.get_job(job_id)
    except ResearchJobNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research job not found",
        ) from None
    return _response(job)


class ResearchJobRename(BaseModel):
    task_name: str = Field(min_length=3, max_length=80)


@router.patch("/{job_id}", response_model=ResearchJobResponse)
def update_research_job(
    job_id: UUID,
    payload: ResearchJobRename,
    service: ResearchJobService = Depends(get_research_job_service),
) -> ResearchJobResponse:
    try:
        return _response(service.rename_job(job_id, payload.task_name))
    except ResearchJobNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research job not found") from None

# Route module intentionally ends with a newline.
@router.post("/{job_id}/archive", response_model=ResearchJobResponse)
def archive_research_job(
    job_id: UUID,
    service: ResearchJobService = Depends(get_research_job_service),
) -> ResearchJobResponse:
    try:
        return _response(service.archive_job(job_id))
    except ResearchJobNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research job not found") from None


@router.post("/{job_id}/restore", response_model=ResearchJobResponse)
def restore_research_job(
    job_id: UUID,
    service: ResearchJobService = Depends(get_research_job_service),
) -> ResearchJobResponse:
    try:
        return _response(service.restore_job(job_id))
    except ResearchJobNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research job not found") from None


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_research_job(
    job_id: UUID,
    service: ResearchJobService = Depends(get_research_job_service),
) -> None:
    try:
        service.delete_job(job_id)
    except ResearchJobNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research job not found") from None


research_router = router
router = APIRouter()
router.include_router(research_router)
router.include_router(conversation_router(ConversationService(ConversationStore(_research_store))))
router.include_router(workflow_router(_workflow_service))
router.include_router(monitor_router(_monitor_service))

