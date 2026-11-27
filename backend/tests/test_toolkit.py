from app.models.research import ResearchResult, ResearchStatus
from app.toolkit import research


class Runner:
    def run(self, request):
        return ResearchResult(status=ResearchStatus.COMPLETED, answer=request.question)


def test_toolkit_uses_research_job_service() -> None:
    from app.services.research_jobs import ResearchJobService

    job = research("What is a research corpus?", service=ResearchJobService(runner=Runner()))
    assert job.status is ResearchStatus.COMPLETED
    assert job.result and job.result.answer == "What is a research corpus?"

