from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict

from app.models.research import ResearchProgress, ResearchRequest, ResearchResult, ResearchStatus
from app.services.research_jobs import (
    ResearchJobNotFoundError,
    ResearchJobService,
)

router = APIRouter(prefix="/research", tags=["research"])

_research_job_service = ResearchJobService()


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
    service: ResearchJobService = Depends(get_research_job_service),
) -> list[ResearchJobResponse]:
    return [_response(job) for job in service.list_jobs(limit)]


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
