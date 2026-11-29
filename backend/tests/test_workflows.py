from pathlib import Path
from uuid import uuid4

import pytest

from app.models.workflows import CreateWorkflow, WorkflowObjective, WorkflowPolicy, WorkflowTask, WorkflowType
from app.services.workflows import WorkflowService
from app.storage.workflows import WorkflowStore
from app.services.research_jobs import ResearchJobService
from app.models.research import ResearchResult, ResearchStatus


class FakeRunner:
    def run(self, request): return ResearchResult(status=ResearchStatus.COMPLETED, task_name="Workflow task", answer="verified answer")


def service(tmp_path: Path): return WorkflowService(WorkflowStore(tmp_path / "workflow.db"))


def test_templates_and_simple_question_use_single_agent(tmp_path: Path):
    item = service(tmp_path)
    assert len(item.templates()) == 6
    run, tasks = item.create(CreateWorkflow(workflow_type=WorkflowType.PRODUCT, objective=WorkflowObjective(question="Compare two tools", scope="public docs")))
    assert run.delegated is False
    assert [task.role for task in tasks] == ["lead_coordinator"]


def test_complex_scope_justifies_delegation_and_persists(tmp_path: Path):
    item = service(tmp_path)
    run, tasks = item.create(CreateWorkflow(workflow_type=WorkflowType.INVESTIGATIVE, objective=WorkflowObjective(question="Trace organizations, claims, sources, relationships, dates and contradictions", scope="Multiple jurisdictions and primary documents across several years"), policy=WorkflowPolicy(max_workers=3)))
    assert run.delegated is True
    assert len(tasks) == 3
    reopened = service(tmp_path)
    assert reopened.get(run.id)[0].id == run.id


def test_lifecycle_and_project_isolation(tmp_path: Path):
    item = service(tmp_path); project = uuid4()
    run, _ = item.create(CreateWorkflow(workflow_type=WorkflowType.HISTORICAL, project_id=project, objective=WorkflowObjective(question="Reconstruct events", scope="1900-1910")))
    assert item.start(run.id).status.value == "running"
    assert item.pause(run.id).status.value == "paused"
    assert item.resume(run.id).status.value == "running"
    assert item.cancel(run.id).status.value == "cancelled"
    assert item.store.list_runs(uuid4()) == []
    assert "started yet" in item.output(run.id).limitations[0]


def test_dag_rejects_missing_dependencies(tmp_path: Path):
    item = service(tmp_path)
    with pytest.raises(ValueError):
        item._validate_dag([WorkflowTask(id=uuid4(), workflow_id=uuid4(), name="bad", role="worker", dependencies=[uuid4()], reason="test")])


def test_start_enqueues_real_research_job_and_output_references_it(tmp_path: Path):
    research = ResearchJobService(runner=FakeRunner())
    item = WorkflowService(WorkflowStore(tmp_path / "workflow.db"), research=research)
    run, tasks = item.create(CreateWorkflow(workflow_type=WorkflowType.PRODUCT, objective=WorkflowObjective(question="Compare products", scope="public sources")))
    item.start(run.id)
    queued = item.store.tasks(run.id)[0]
    assert queued.research_job_id is not None
    finished = research.run_job(queued.research_job_id)
    assert finished.status is ResearchStatus.COMPLETED
    output = item.output(run.id)
    assert str(queued.research_job_id) in output.report
    assert output.research_job_ids == [queued.research_job_id]
