from __future__ import annotations

from uuid import UUID, uuid4

from app.models.workflows import CreateWorkflow, TaskStatus, WorkflowObjective, WorkflowOutput, WorkflowRun, WorkflowStatus, WorkflowTask, WorkflowTemplate, WorkflowType
from app.storage.workflows import WorkflowStore
from app.models.research import ResearchRequest
from app.services.research_jobs import ResearchJobService, ResearchJobWorker
from threading import Thread


TEMPLATES = {
    WorkflowType.COMPETITIVE: ("Competitive intelligence", "Compare organizations, products, or public developments.", ["official", "company", "trade_press"]),
    WorkflowType.TECHNICAL: ("Technical teardown", "Inspect public technical documentation and specifications.", ["documentation", "specification", "changelog"]),
    WorkflowType.PRODUCT: ("Product comparison", "Compare products using evidence-backed dimensions.", ["official", "specification", "review"]),
    WorkflowType.REGULATORY: ("Regulatory or policy brief", "Summarize primary policy evidence by jurisdiction and date.", ["official", "legal", "policy"]),
    WorkflowType.HISTORICAL: ("Historical reconstruction", "Build a dated chronology while preserving uncertainty.", ["archive", "primary", "secondary"]),
    WorkflowType.INVESTIGATIVE: ("Investigative analysis", "Trace entities, claims, sources, and relationships.", ["primary", "official", "report"]),
}


class WorkflowService:
    def __init__(self, store: WorkflowStore | None = None, research: ResearchJobService | None = None, *, start_worker: bool = False):
        self.store = store or WorkflowStore()
        self.research = research or ResearchJobService()
        self.worker = ResearchJobWorker(self.research)
        if start_worker: self.worker.start()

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
            task = WorkflowTask(id=uuid4(), workflow_id=run.id, name=f"{role.replace('_', ' ').title()} observation", role=role, dependencies=[previous], reason=reason, budget_units=2, objective=body.objective.question, source_scope=body.policy.source_types, project_id=body.project_id)
            tasks.append(task); previous = task.id
        self._validate_dag(tasks)
        self.store.save_run(run)
        for task in tasks: self.store.save_task(task)
        return run, tasks

    def get(self, workflow_id: UUID):
        run = self.store.get_run(workflow_id)
        if run is None: raise KeyError("Workflow not found.")
        tasks = self.store.tasks(workflow_id)
        if run.status is WorkflowStatus.RUNNING:
            by_id = {task.id: task for task in tasks}
            changed = False
            for task in tasks:
                if task.research_job_id is not None or any(by_id[dep].research_job_id is None for dep in task.dependencies): continue
                dependency_jobs = [self.research.get_job(by_id[dep].research_job_id) for dep in task.dependencies if by_id[dep].research_job_id]
                if not dependency_jobs or not all(job.status.value in {"completed", "partial", "failed", "cancelled"} for job in dependency_jobs): continue
                if any(job.status.value in {"failed", "cancelled"} for job in dependency_jobs):
                    self.store.save_task(task.model_copy(update={"status": TaskStatus.FAILED, "observation": "Dependency failed; lead decision required.", "revision": task.revision + 1})); continue
                job = self.research.create_job(ResearchRequest(question=task.objective or run.objective.question, project_id=run.project_id))
                self.store.save_task(task.model_copy(update={"research_job_id": job.job_id, "status": TaskStatus.QUEUED, "revision": task.revision + 1})); changed = True
            if changed: tasks = self.store.tasks(workflow_id)
        return run, tasks, self.store.output(workflow_id)

    def start(self, workflow_id: UUID):
        run, tasks, _ = self.get(workflow_id)
        if run.status in {WorkflowStatus.CANCELLED, WorkflowStatus.COMPLETED}: return run
        # Enqueue only the first eligible task. Later tasks are scheduled after
        # their dependency job reaches a terminal state.
        for task in tasks:
            if task.research_job_id is None and not task.dependencies:
                job = self.research.create_job(ResearchRequest(question=task.objective or run.objective.question, project_id=run.project_id))
                self.store.save_task(task.model_copy(update={"research_job_id": job.job_id, "status": TaskStatus.QUEUED if hasattr(TaskStatus, 'QUEUED') else TaskStatus.PENDING, "revision": task.revision + 1}))
                break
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
        if output and run.status in {WorkflowStatus.COMPLETED, WorkflowStatus.PARTIAL, WorkflowStatus.FAILED, WorkflowStatus.CANCELLED}: return output
        completed, partial, failed, jobs, evidence = [], [], [], [], 0
        for task in tasks:
            if not task.research_job_id: continue
            job = self.research.get_job(task.research_job_id); jobs.append(job.job_id)
            mapped = {"completed": TaskStatus.COMPLETED, "partial": TaskStatus.PARTIAL, "failed": TaskStatus.FAILED, "cancelled": TaskStatus.CANCELLED, "running": TaskStatus.RUNNING, "queued": TaskStatus.PENDING}.get(job.status.value, TaskStatus.PENDING)
            self.store.save_task(task.model_copy(update={"status": mapped, "revision": task.revision + 1}))
            if job.status.value == "completed": completed.append(task.id); evidence += len(job.result.evidence.assessments) if job.result and job.result.evidence else 0
            elif job.status.value == "partial": partial.append(task.id)
            elif job.status.value in {"failed", "cancelled"}: failed.append(task.id)
        if jobs and len(completed) + len(partial) + len(failed) == len(jobs):
            terminal = WorkflowStatus.COMPLETED if completed and not partial and not failed else WorkflowStatus.PARTIAL if completed or partial else WorkflowStatus.FAILED
            run = self.store.save_run(run.model_copy(update={"status": terminal, "revision": run.revision + 1, "stop_reason": "All scheduled research tasks reached a terminal state."}))
        if not completed and not partial and not failed:
            limitations = ["Workflow is planned but no research job has been started yet."]
        else:
            limitations = ["Only evidence retained by the research engine is included; worker plans are not evidence."]
        report = f"{run.template.name}: {run.objective.question}\n\nLead decision: {'delegation was justified.' if run.delegated else 'single-agent execution was selected.'}\n\nResearch jobs: {', '.join(str(x) for x in jobs) or 'none'}\nCompleted tasks: {len(completed)}; partial: {len(partial)}; failed: {len(failed)}."
        return self.store.save_output(WorkflowOutput(id=uuid4(), workflow_id=workflow_id, status=run.status, report=report, limitations=limitations, research_job_ids=jobs, evidence_count=evidence, completed_tasks=completed, partial_tasks=partial, failed_tasks=failed, unresolved_gaps=limitations))
