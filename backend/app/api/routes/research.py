from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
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
from app.execution import ConfiguredResearchRunner

from app.models.research import ResearchProgress, ResearchRequest, ResearchResult, ResearchStatus
from app.services.research_jobs import (
    ResearchJobNotFoundError,
    ResearchJobService,
    PersistentResearchJobStore,
    ResearchJobWorker,
)

router = APIRouter(prefix="/research", tags=["research"])

def get_research_job_service(request: Request) -> ResearchJobService:
    return request.app.state.research_service


class ResearchJobCreated(BaseModel):
    job_id: UUID
    status: ResearchStatus


class AttachmentSummary(BaseModel):
    kind: str
    name: str
    mime_type: str | None = None
    size_bytes: int | None = None
    url: str | None = None


class ResearchRequestSummary(BaseModel):
    question: str
    language: str = "en"
    response_language: str = "auto"
    prior_user_questions: list[str] = Field(default_factory=list)
    attachments: list[AttachmentSummary] = Field(default_factory=list)


class ResearchJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: UUID
    request: ResearchRequestSummary
    task_name: str | None = None
    archived: bool = False
    status: ResearchStatus
    result: ResearchResult | None = None
    error: str | None = None
    progress: ResearchProgress
    created_at: datetime
    updated_at: datetime


def _response(job, shared: bool = False) -> ResearchJobResponse:
    result = job.result
    if shared and result:
        result = result.model_copy(update={"model_response": None})
    return ResearchJobResponse(
        job_id=job.job_id,
        request=ResearchRequestSummary(
            question=job.request.question,
            language=job.request.language,
            response_language=job.request.response_language,
            prior_user_questions=list(job.request.prior_user_questions),
            attachments=[AttachmentSummary(kind=item.kind, name=item.name, mime_type=item.mime_type,
                                           size_bytes=item.size_bytes, url=str(item.url) if item.url else None)
                         for item in job.request.attachments],
        ),
        task_name=job.task_name,
        archived=job.archived,
        status=job.status,
        result=result,
        error=job.error,
        progress=job.progress,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


@router.get("", response_model=list[ResearchJobResponse])
def list_research_jobs(
    request: Request,
    limit: int = Query(default=50, ge=1, le=100),
    include_archived: bool = Query(default=False),
    service: ResearchJobService = Depends(get_research_job_service),
) -> list[ResearchJobResponse]:
    return [_response(job, request.app.state.shared) for job in service.list_jobs(limit, include_archived)]


@router.post(
    "",
    response_model=ResearchJobCreated,
    status_code=status.HTTP_201_CREATED,
)
def create_research_job(
    request: ResearchRequest,
    http: Request,
    background: BackgroundTasks,
    service: ResearchJobService = Depends(get_research_job_service),
) -> ResearchJobCreated:
    if request.workflow is not None or request.monitor_id is not None:
        raise HTTPException(422, "Workflow and monitor jobs must use their respective APIs.")
    job = service.create_job(request)
    if not http.app.state.shared:
        background.add_task(service.run_job, job.job_id)
    return ResearchJobCreated(job_id=job.job_id, status=job.status)


@router.get("/{job_id}", response_model=ResearchJobResponse)
def get_research_job(
    job_id: UUID,
    request: Request,
    service: ResearchJobService = Depends(get_research_job_service),
) -> ResearchJobResponse:
    try:
        job = service.get_job(job_id)
    except ResearchJobNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research job not found",
        ) from None
    return _response(job, request.app.state.shared)


class ResearchJobRename(BaseModel):
    task_name: str = Field(min_length=3, max_length=80)


@router.patch("/{job_id}", response_model=ResearchJobResponse)
def update_research_job(
    job_id: UUID,
    payload: ResearchJobRename,
    request: Request,
    service: ResearchJobService = Depends(get_research_job_service),
) -> ResearchJobResponse:
    try:
        return _response(service.rename_job(job_id, payload.task_name), request.app.state.shared)
    except ResearchJobNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research job not found") from None

# Route module intentionally ends with a newline.
@router.post("/{job_id}/archive", response_model=ResearchJobResponse)
def archive_research_job(
    job_id: UUID,
    request: Request,
    service: ResearchJobService = Depends(get_research_job_service),
) -> ResearchJobResponse:
    try:
        return _response(service.archive_job(job_id), request.app.state.shared)
    except ResearchJobNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research job not found") from None


@router.post("/{job_id}/restore", response_model=ResearchJobResponse)
def restore_research_job(
    job_id: UUID,
    request: Request,
    service: ResearchJobService = Depends(get_research_job_service),
) -> ResearchJobResponse:
    try:
        return _response(service.restore_job(job_id), request.app.state.shared)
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


def workspace_routes(store: PersistentResearchJobStore, runner: ConfiguredResearchRunner) -> tuple[APIRouter, ResearchJobService, ResearchJobWorker]:
    container = APIRouter()
    jobs = ResearchJobService(store=store, runner=runner)
    workflow = WorkflowService(WorkflowStore(store.path), jobs)
    monitors = MonitorService(MonitorStore(store), jobs)
    container.include_router(router)
    container.include_router(conversation_router(ConversationService(ConversationStore(store))))
    container.include_router(workflow_router(workflow))
    container.include_router(monitor_router(monitors))
    worker = ResearchJobWorker(jobs, advance_workflows=workflow.advance_active, advance_monitors=monitors.advance)
    return container, jobs, worker

