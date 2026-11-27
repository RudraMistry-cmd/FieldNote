"""Small reusable Python interface backed by the same research job engine."""

from app.models.research import ResearchJob, ResearchRequest
from app.services.research_jobs import ResearchJobService


def research(question: str, *, service: ResearchJobService | None = None) -> ResearchJob:
    """Run one question through the same engine used by the HTTP API."""
    return (service or ResearchJobService()).submit_job(ResearchRequest(question=question))

