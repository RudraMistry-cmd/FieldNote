from __future__ import annotations

from uuid import UUID, uuid4

from app.models.workflows import CreateWorkflow, TaskStatus, WorkflowObjective, WorkflowOutput, WorkflowRun, WorkflowStatus, WorkflowTask, WorkflowTemplate, WorkflowType
from app.storage.workflows import WorkflowStore


TEMPLATES = {
    WorkflowType.COMPETITIVE: ("Competitive intelligence", "Compare organizations, products, or public developments.", ["official", "company", "trade_press"]),
    WorkflowType.TECHNICAL: ("Technical teardown", "Inspect public technical documentation and specifications.", ["documentation", "specification", "changelog"]),
    WorkflowType.PRODUCT: ("Product comparison", "Compare products using evidence-backed dimensions.", ["official", "specification", "review"]),
    WorkflowType.REGULATORY: ("Regulatory or policy brief", "Summarize primary policy evidence by jurisdiction and date.", ["official", "legal", "policy"]),
    WorkflowType.HISTORICAL: ("Historical reconstruction", "Build a dated chronology while preserving uncertainty.", ["archive", "primary", "secondary"]),
    WorkflowType.INVESTIGATIVE: ("Investigative analysis", "Trace entities, claims, sources, and relationships.", ["primary", "official", "report"]),
}


class WorkflowService:
    def __init__(self, store: WorkflowStore | None = None): self.store = store or WorkflowStore()

    def templates(self):
        return [WorkflowTemplate(id=kind.value, workflow_type=kind, name=name, description=description, expected_source_types=source_types, evidence_criteria=["direct excerpt", "source provenance"], stopping_criteria=["budget exhausted", "coverage sufficient"]) for kind, (name, description, source_types) in TEMPLATES.items()]

    @staticmethod
    def _validate_dag(tasks: list[WorkflowTask]):
        known = {t.id for t in tasks}
        if any(dep not in known for t in tasks for dep in t.dependencies): raise ValueError("Workflow task dependency does not exist.")
        visiting: set[UUID] = set(); visited: set[UUID] = set(); by_id = {t.id: t for t in tasks}
        def visit(item: UUID):
            if item in visiting: raise ValueError("Workflow task dependencies contain a cycle.")
            if item in visited: return
            visiting.add(item)
            for dep in by_id[item].dependencies: visit(dep)
            visiting.remove(item); visited.add(item)
        for task in tasks: visit(task.id)

    def create(self, body: CreateWorkflow) -> tuple[WorkflowRun, list[WorkflowTask]]:
        template = next(x for x in self.templates() if x.workflow_type is body.workflow_type)
        complexity = len(body.objective.question.split()) + len(body.objective.scope.split()) + len(body.objective.expected_outputs)
        delegated = bool(body.policy.allow_delegation and complexity >= 12 and body.policy.max_workers > 1)
        reason = "Delegated because the objective has multiple dimensions or source types." if delegated else "Single-agent path selected because delegation would not add measurable benefit."
        run = WorkflowRun(id=uuid4(), project_id=body.project_id, template=template, objective=body.objective, policy=body.policy, delegated=delegated, delegation_reason=reason)
        roles = ["lead_coordinator"]
        if delegated: roles += ["search_investigator", "evidence_verifier"]
        tasks = [WorkflowTask(id=uuid4(), workflow_id=run.id, name="Define scope and evidence criteria", role=roles[0], reason="Lead owns scope and stopping decisions.", budget_units=1)]
        previous = tasks[0].id
        for role in roles[1:]:
            task = WorkflowTask(id=uuid4(), workflow_id=run.id, name=f"{role.replace('_', ' ').title()} observation", role=role, dependencies=[previous], reason=reason, budget_units=2)
            tasks.append(task); previous = task.id
        self._validate_dag(tasks)
        self.store.save_run(run)
        for task in tasks: self.store.save_task(task)
        return run, tasks

    def get(self, workflow_id: UUID):
        run = self.store.get_run(workflow_id)
        if run is None: raise KeyError("Workflow not found.")
        return run, self.store.tasks(workflow_id), self.store.output(workflow_id)

    def start(self, workflow_id: UUID):
        run, tasks, _ = self.get(workflow_id)
        if run.status in {WorkflowStatus.CANCELLED, WorkflowStatus.COMPLETED}: return run
        run = run.model_copy(update={"status": WorkflowStatus.RUNNING, "revision": run.revision + 1})
        self.store.save_run(run)
        return run

    def pause(self, workflow_id: UUID): return self._transition(workflow_id, WorkflowStatus.PAUSED, "Paused by user.")
    def resume(self, workflow_id: UUID): return self._transition(workflow_id, WorkflowStatus.RUNNING, None)
    def cancel(self, workflow_id: UUID): return self._transition(workflow_id, WorkflowStatus.CANCELLED, "Cancelled by user; partial observations retained.")
    def _transition(self, workflow_id: UUID, status: WorkflowStatus, reason: str | None):
        run, _, _ = self.get(workflow_id)
        updated = run.model_copy(update={"status": status, "stop_reason": reason, "revision": run.revision + 1})
        return self.store.save_run(updated)

    def output(self, workflow_id: UUID):
        run, tasks, output = self.get(workflow_id)
        if output: return output
        limitations = ["Workflow planning is complete; research observations still require execution through the existing research engine."]
        report = f"{run.template.name}: {run.objective.question}\n\nLead decision: {'delegation was justified.' if run.delegated else 'single-agent execution was selected.'}\n\nNo claim is verified by the workflow plan alone; the workflow output is not verified evidence."
        return self.store.save_output(WorkflowOutput(id=uuid4(), workflow_id=workflow_id, status=run.status, report=report, limitations=limitations))
