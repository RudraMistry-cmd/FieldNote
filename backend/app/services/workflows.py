from __future__ import annotations

from threading import RLock
from uuid import UUID, uuid4, uuid5

from app.models.evidence import EvidenceStatus
from app.models.research import ResearchRequest, ResearchStatus, WorkflowResearchScope
from app.models.workflows import (
    CreateWorkflow, TaskStatus, WorkflowOutput, WorkflowRun, WorkflowStatus,
    WorkflowTask, WorkflowTemplate, WorkflowType,
)
from app.services.research_jobs import ResearchJobNotFoundError, ResearchJobService
from app.storage.workflows import WorkflowStore


TEMPLATES = {
    WorkflowType.COMPETITIVE: ("Competitive intelligence", "Compare organizations, products, or public developments.", ["official", "company", "trade_press"]),
    WorkflowType.TECHNICAL: ("Technical teardown", "Inspect public technical documentation and specifications.", ["documentation", "specification", "changelog"]),
    WorkflowType.PRODUCT: ("Product comparison", "Compare products using evidence-backed dimensions.", ["official", "specification", "review"]),
    WorkflowType.REGULATORY: ("Regulatory or policy brief", "Summarize primary policy evidence by jurisdiction and date.", ["official", "legal", "policy"]),
    WorkflowType.HISTORICAL: ("Historical reconstruction", "Build a dated chronology while preserving uncertainty.", ["archive", "primary", "secondary"]),
    WorkflowType.INVESTIGATIVE: ("Investigative analysis", "Trace entities, claims, sources, and relationships.", ["primary", "official", "report"]),
}

_TERMINAL = {TaskStatus.COMPLETED, TaskStatus.PARTIAL, TaskStatus.FAILED, TaskStatus.CANCELLED}
_ACTIVE = {WorkflowStatus.QUEUED, WorkflowStatus.RUNNING, WorkflowStatus.PAUSED}
_ROLES = (
    ("lead_coordinator", "Investigate the objective and establish the baseline evidence."),
    ("search_investigator", "Find independent primary sources that qualify the baseline."),
    ("evidence_verifier", "Look for counterevidence and identify unresolved disagreements."),
)


def _job_id(task: WorkflowTask) -> UUID:
    return uuid5(task.workflow_id, str(task.id))


class WorkflowService:
    def __init__(self, store: WorkflowStore, research: ResearchJobService) -> None:
        self.store = store
        self.research = research
        self._lock = RLock()

    def templates(self) -> list[WorkflowTemplate]:
        return [
            WorkflowTemplate(id=kind.value, workflow_type=kind, name=name, description=description,
                             expected_source_types=source_types, evidence_criteria=["direct excerpt", "source provenance"],
                             stopping_criteria=["budget exhausted", "coverage sufficient"])
            for kind, (name, description, source_types) in TEMPLATES.items()
        ]

    @staticmethod
    def _validate_dag(tasks: list[WorkflowTask]) -> None:
        by_id = {task.id: task for task in tasks}
        if len(by_id) != len(tasks) or any(dep not in by_id for task in tasks for dep in task.dependencies):
            raise ValueError("Workflow task identifiers or dependencies are invalid.")
        visiting: set[UUID] = set()
        visited: set[UUID] = set()

        def visit(task_id: UUID) -> None:
            if task_id in visiting:
                raise ValueError("Workflow task dependencies contain a cycle.")
            if task_id in visited:
                return
            visiting.add(task_id)
            for dependency in by_id[task_id].dependencies:
                visit(dependency)
            visiting.remove(task_id)
            visited.add(task_id)

        for task in tasks:
            visit(task.id)

    def create(self, body: CreateWorkflow) -> tuple[WorkflowRun, list[WorkflowTask]]:
        template = next(item for item in self.templates() if item.workflow_type is body.workflow_type)
        policy = body.policy
        complexity = len(body.objective.question.split()) + len(body.objective.scope.split()) + len(body.objective.expected_outputs)
        task_count = min(len(_ROLES), policy.max_tasks, policy.budget_units, policy.max_workers)
        delegated = policy.allow_delegation and complexity >= 12 and task_count > 1
        reason = ("Delegation separates the baseline and independent checks within the task budget."
                  if delegated else "One lead task fits the objective and the configured limits.")
        run = WorkflowRun(id=uuid4(), project_id=body.project_id, template=template, objective=body.objective,
                          policy=policy, delegated=delegated, delegation_reason=reason)
        roles = _ROLES[:task_count if delegated else 1]
        allocation = min(3, policy.budget_units // len(roles))
        tasks: list[WorkflowTask] = []
        for role, objective in roles:
            tasks.append(WorkflowTask(
                id=uuid4(), workflow_id=run.id, project_id=run.project_id, name=role.replace("_", " ").capitalize(),
                role=role, dependencies=[tasks[-1].id] if tasks else [], reason=objective,
                objective=objective, budget_units=allocation, source_scope=policy.source_types or template.expected_source_types,
            ))
        self._validate_dag(tasks)
        self.store.create(run, tasks)
        return run, tasks

    def _read(self, workflow_id: UUID, project_id: UUID | None) -> WorkflowRun:
        run = self.store.get_run(workflow_id)
        if run is None or run.project_id != project_id:
            raise KeyError("Workflow not found.")
        return run

    def _job(self, task: WorkflowTask):
        try:
            return self.research.get_job(task.research_job_id or _job_id(task))
        except ResearchJobNotFoundError:
            return None

    def _sync(self, task: WorkflowTask, *, index: bool = False) -> WorkflowTask:
        job = self._job(task)
        if job is None:
            if task.research_job_id and task.status not in _TERMINAL:
                return self._update_task(task, status=TaskStatus.FAILED, observation="Linked research job is unavailable.")
            return task
        if index:
            job = self.research.index_evidence(job)
        return self._update_task(
            task, research_job_id=job.job_id, status=TaskStatus(job.status.value),
            progress=job.progress.message, diagnostic=job.progress.diagnostic,
            recovered=job.progress.stage == "recovered", source_count=len(job.result.sources) if job.result else 0,
        )

    def _update_task(self, task: WorkflowTask, **updates) -> WorkflowTask:
        if all(getattr(task, key) == value for key, value in updates.items()):
            return task
        return self.store.save_task(task.model_copy(update={**updates, "revision": task.revision + 1}))

    def _update_run(self, run: WorkflowRun, **updates) -> WorkflowRun:
        if all(getattr(run, key) == value for key, value in updates.items()):
            return run
        return self.store.save_run(run.model_copy(update={**updates, "revision": run.revision + 1}))

    def _enqueue(self, run: WorkflowRun, task: WorkflowTask, observation: str | None) -> WorkflowTask:
        objective = task.objective or task.reason
        scope = WorkflowResearchScope(
            workflow_id=run.id, task_id=task.id, role=task.role, objective=objective,
            scope=run.objective.scope, source_types=tuple(task.source_scope), budget_units=task.budget_units,
        )
        request = ResearchRequest(question=f"{run.objective.question}\n\nTask objective: {objective}",
                                  project_id=run.project_id, workflow=scope)
        job = self.research.create_job(request, job_id=_job_id(task))
        return self._update_task(task, research_job_id=job.job_id, status=TaskStatus(job.status.value),
                                 observation=observation, progress=job.progress.message)

    def _advance(self, run: WorkflowRun) -> WorkflowRun:
        tasks = self.store.tasks(run.id)
        self._validate_dag(tasks)
        by_id = {task.id: self._sync(task, index=True) for task in tasks}
        budget_used = sum(task.budget_units for task in by_id.values() if task.research_job_id)
        for task in tasks:
            current = by_id[task.id]
            if current.research_job_id or current.status in _TERMINAL:
                continue
            dependencies = [by_id[dependency] for dependency in current.dependencies]
            if any(dependency.status not in _TERMINAL for dependency in dependencies):
                continue
            if any(dependency.status in {TaskStatus.FAILED, TaskStatus.CANCELLED} for dependency in dependencies):
                by_id[task.id] = self._update_task(current, status=TaskStatus.FAILED,
                                                  observation="Lead stopped this task because a prerequisite failed or was cancelled.")
            elif budget_used + current.budget_units > run.policy.budget_units:
                by_id[task.id] = self._update_task(current, status=TaskStatus.FAILED,
                                                  observation="Lead stopped this task because its allocation exceeds the workflow budget.")
            else:
                observation = ("Lead continued with a limited baseline after a partial prerequisite."
                               if any(dep.status is TaskStatus.PARTIAL for dep in dependencies) else None)
                by_id[task.id] = self._enqueue(run, current, observation)
                budget_used += current.budget_units
        if by_id and all(task.status in _TERMINAL for task in by_id.values()):
            statuses = {task.status for task in by_id.values()}
            status = (WorkflowStatus.COMPLETED if statuses == {TaskStatus.COMPLETED}
                      else WorkflowStatus.PARTIAL if statuses & {TaskStatus.COMPLETED, TaskStatus.PARTIAL}
                      else WorkflowStatus.FAILED)
            return self._update_run(run, status=status, budget_used=budget_used,
                                    stop_reason="All planned tasks reached a terminal state.")
        return self._update_run(run, budget_used=budget_used)

    def advance_active(self) -> None:
        with self._lock:
            for run in self.store.running():
                try:
                    self._advance(run)
                except KeyError:
                    # A project can be deleted while the worker is between ticks.
                    continue

    def get(self, workflow_id: UUID, project_id: UUID | None = None):
        with self._lock:
            run = self._read(workflow_id, project_id)
            tasks = [self._sync(task) for task in self.store.tasks(workflow_id)]
            return run, tasks, self._output(run, tasks) if run.status not in _ACTIVE else None

    def start(self, workflow_id: UUID, project_id: UUID | None = None) -> WorkflowRun:
        with self._lock:
            run = self._read(workflow_id, project_id)
            if run.status is WorkflowStatus.QUEUED:
                run = self._update_run(run, status=WorkflowStatus.RUNNING)
            return self._advance(run) if run.status is WorkflowStatus.RUNNING else run

    def pause(self, workflow_id: UUID, project_id: UUID | None = None) -> WorkflowRun:
        return self._transition(workflow_id, project_id, WorkflowStatus.PAUSED)

    def resume(self, workflow_id: UUID, project_id: UUID | None = None) -> WorkflowRun:
        return self._transition(workflow_id, project_id, WorkflowStatus.RUNNING)

    def cancel(self, workflow_id: UUID, project_id: UUID | None = None) -> WorkflowRun:
        return self._transition(workflow_id, project_id, WorkflowStatus.CANCELLED)

    def _transition(self, workflow_id: UUID, project_id: UUID | None, target: WorkflowStatus) -> WorkflowRun:
        with self._lock:
            run = self._read(workflow_id, project_id)
            if run.status not in _ACTIVE or target is run.status:
                return run
            if target is WorkflowStatus.RUNNING and run.status is not WorkflowStatus.PAUSED:
                return run
            action = {WorkflowStatus.PAUSED: self.research.pause_job, WorkflowStatus.RUNNING: self.research.resume_job,
                      WorkflowStatus.CANCELLED: self.research.cancel_job}[target]
            for task in self.store.tasks(workflow_id):
                job = self._job(task)
                if job:
                    action(job.job_id)
                    self._sync(task)
                elif target is WorkflowStatus.CANCELLED:
                    self._update_task(task, status=TaskStatus.CANCELLED, observation="Cancelled before research started.")
            reason = {WorkflowStatus.PAUSED: "Paused by the user.", WorkflowStatus.RUNNING: None,
                      WorkflowStatus.CANCELLED: "Cancelled by the user. Finished task evidence is retained."}[target]
            run = self._update_run(run, status=target, stop_reason=reason)
            return self._advance(run) if target is WorkflowStatus.RUNNING else run

    def output(self, workflow_id: UUID, project_id: UUID | None = None) -> WorkflowOutput:
        with self._lock:
            run, tasks, output = self.get(workflow_id, project_id)
            return output or self._output(run, tasks)

    def _output(self, run: WorkflowRun, tasks: list[WorkflowTask]) -> WorkflowOutput:
        jobs, gaps, conflicts, passages = [], [], [], []
        limitations = []
        for task in tasks:
            if task.observation:
                limitations.append(task.observation)
            job = self._job(task)
            if not job:
                continue
            jobs.append(job.job_id)
            if job.error:
                limitations.append(f"{task.name}: {job.error}")
            if job.status not in {ResearchStatus.COMPLETED, ResearchStatus.PARTIAL} or not job.result:
                continue
            for item in job.result.evidence.assessments if job.result.evidence else ():
                if item.status is EvidenceStatus.CONFLICTING:
                    conflicts.append(item)
            if job.result.evidence:
                gaps.extend(job.result.evidence.unresolved)
            if self.research.graph:
                passages.extend(self.research.graph.store.edges(job_id=job.job_id))
        counts = {status: [task.id for task in tasks if task.status is status] for status in _TERMINAL}
        if not passages:
            limitations.append("No verified evidence passages are available for this workflow.")
        return WorkflowOutput(
            id=uuid5(run.id, "output"), workflow_id=run.id, status=run.status, research_job_ids=jobs,
            report=f"Research jobs: {', '.join(str(job) for job in jobs) or 'none'}. Lead kept each task's findings and limitations separate.",
            claim_ids=list(dict.fromkeys(edge.claim_id for edge in passages)), evidence_count=len(passages), passages=passages,
            completed_tasks=counts[TaskStatus.COMPLETED], partial_tasks=counts[TaskStatus.PARTIAL],
            failed_tasks=counts[TaskStatus.FAILED], cancelled_tasks=counts[TaskStatus.CANCELLED],
            limitations=list(dict.fromkeys(limitations)), unresolved_gaps=list(dict.fromkeys(gaps)),
            contradictions=conflicts, created_at=run.created_at, stop_reason=run.stop_reason, budget_used=run.budget_used,
        )
