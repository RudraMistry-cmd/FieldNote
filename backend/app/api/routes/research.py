from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.models.research import ResearchRequest, ResearchResult, ResearchStatus
from app.services.research_jobs import (
    InMemoryResearchJobStore,
    PlaceholderResearchRunner,
    ResearchJobNotFoundError,
    ResearchJobService,
)

router = APIRouter(prefix="/research", tags=["research"])

_research_job_service = ResearchJobService(
    store=InMemoryResearchJobStore(),
    runner=PlaceholderResearchRunner(),
)


def get_research_job_service() -> ResearchJobService:
    return _research_job_service


class ResearchJobCreated(BaseModel):
    job_id: UUID
    status: ResearchStatus


class ResearchJobResponse(BaseModel):
    job_id: UUID
    status: ResearchStatus
    result: ResearchResult | None = None
    error: str | None = None


@router.post(
    "",
    response_model=ResearchJobCreated,
    status_code=status.HTTP_201_CREATED,
)
def create_research_job(
    request: ResearchRequest,
    service: ResearchJobService = Depends(get_research_job_service),
) -> ResearchJobCreated:
    job = service.submit_job(request)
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

    return ResearchJobResponse(
        job_id=job.job_id,
        status=job.status,
        result=job.result,
        error=job.error,
    )
