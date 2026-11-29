import { useEffect, useId, useState } from "react"
import { changeWorkflow, createWorkflow, getWorkflow, workflowTemplates } from "./workflows"
import type { WorkflowDetail, WorkflowRun, WorkflowTask, WorkflowTemplate } from "./workflows"
import { Button } from "./ui"

function TaskDetails({ task }: { task: WorkflowTask }) {
  return (
    <li>
      <details>
        <summary>{task.name} · {task.status}{task.recovered ? " · recovered" : ""}</summary>
        <p>{task.objective}</p>
        <p>{task.progress ?? task.observation ?? "Waiting for prerequisites or for the workflow to start."}</p>
        {task.observation && task.progress ? <p>{task.observation}</p> : null}
        {task.diagnostic ? <p>Diagnostic: {task.diagnostic.code} · {task.diagnostic.stage}</p> : null}
        {task.research_job_id ? <p>Research job <code>{task.research_job_id}</code> · {task.source_count} sources</p> : null}
        {task.source_scope.length ? <p>Preferred sources: {task.source_scope.join(", ")}</p> : null}
      </details>
    </li>
  )
}

export function WorkflowWorkspace() {
  const [templates, setTemplates] = useState<WorkflowTemplate[]>([])
  const [selected, setSelected] = useState("")
  const [question, setQuestion] = useState("")
  const [scope, setScope] = useState("")
  const [delegation, setDelegation] = useState(false)
  const [run, setRun] = useState<WorkflowRun | null>(null)
  const [detail, setDetail] = useState<WorkflowDetail | null>(null)
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  const id = useId()
  const runId = run?.id
  const status = run?.status

  useEffect(() => {
    void workflowTemplates().then((items) => {
      setTemplates(items)
      setSelected(items[0]?.id ?? "")
    }).catch((failure: Error) => setError(failure.message))
  }, [])

  useEffect(() => {
    if (!runId || busy) return
    const controller = new AbortController()
    let timer: number | undefined
    async function poll(workflowId: string) {
      try {
        const next = await getWorkflow(workflowId, controller.signal)
        if (controller.signal.aborted) return
        setRun(next.run)
        setDetail(next)
        setError("")
        if (next.run.status === "running") {
          timer = window.setTimeout(() => void poll(workflowId), 1500)
        }
      } catch (failure) {
        if (controller.signal.aborted) return
        setError(failure instanceof Error ? failure.message : "Workflow status unavailable.")
        if (status === "running") timer = window.setTimeout(() => void poll(workflowId), 3000)
      }
    }
    void poll(runId)
    return () => {
      controller.abort()
      window.clearTimeout(timer)
    }
  }, [runId, status, busy])

  async function perform(action: () => Promise<WorkflowRun>) {
    setBusy(true)
    setError("")
    try {
      const next = await action()
      setDetail((current) => current?.run.id === next.id ? current : null)
      setRun(next)
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "The workflow request failed.")
    } finally {
      setBusy(false)
    }
  }

  const output = detail?.output
  return (
    <section className="workflow-workspace" aria-labelledby={id + "-heading"}>
      <header>
        <p className="eyebrow">Specialized research</p>
        <h1 id={id + "-heading"}>Choose a research workflow</h1>
      </header>
      <form className="workflow-form" aria-busy={busy} onSubmit={(event) => {
        event.preventDefault()
        void perform(() => createWorkflow({
          workflow_type: selected,
          objective: { question, scope, expected_outputs: ["evidence-backed report"] },
          policy: { allow_delegation: delegation },
        }))
      }}>
        <label htmlFor={id + "-template"}>Workflow type</label>
        <select id={id + "-template"} value={selected} onChange={(event) => setSelected(event.target.value)}>
          {templates.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select>
        <label htmlFor={id + "-question"}>Objective</label>
        <textarea id={id + "-question"} rows={3} required maxLength={2000} value={question} onChange={(event) => setQuestion(event.target.value)} />
        <label htmlFor={id + "-scope"}>Scope and limits</label>
        <textarea id={id + "-scope"} rows={2} required maxLength={2000} value={scope} onChange={(event) => setScope(event.target.value)} />
        <label className="workflow-delegation-option">
          <input type="checkbox" checked={delegation} onChange={(event) => setDelegation(event.target.checked)} />
          Allow delegation when the objective calls for it
        </label>
        <Button variant="primary" type="submit" disabled={!selected || !question.trim() || !scope.trim() || busy}>Preview workflow plan</Button>
      </form>
      {error ? <p className="model-error" role="alert">{error}</p> : null}
      {run ? <article className="workflow-plan">
        <p className="workflow-status" role="status">{run.status === "queued" ? "Planned" : run.status}</p>
        <h2>{run.template.name}</h2>
        <p>{run.objective.question}</p>
        <p><strong>Scope</strong> {run.objective.scope}</p>
        <p className="workflow-decision">{run.delegation_reason}</p>
        <p>Allocated budget {run.budget_used} / {run.policy.budget_units}</p>
        {run.stop_reason ? <p>{run.stop_reason}</p> : null}
        <div className="workflow-actions">
          {run.status === "queued" ? <Button disabled={busy} onClick={() => void perform(() => changeWorkflow(run.id, "start"))}>Start workflow</Button> : null}
          {run.status === "running" ? <Button disabled={busy} onClick={() => void perform(() => changeWorkflow(run.id, "pause"))}>Pause workflow</Button> : null}
          {run.status === "paused" ? <Button disabled={busy} onClick={() => void perform(() => changeWorkflow(run.id, "resume"))}>Resume workflow</Button> : null}
          {["queued", "running", "paused"].includes(run.status) ? <Button disabled={busy} onClick={() => void perform(() => changeWorkflow(run.id, "cancel"))}>Cancel workflow</Button> : null}
        </div>
        <section className="workflow-tasks" aria-label="Workflow task activity">
          <h3>Task activity</h3>
          {detail?.tasks.length ? <ul>{detail.tasks.map((task) => <TaskDetails key={task.id} task={task} />)}</ul> : <p>Loading task activity…</p>}
        </section>
        {output ? <section className="workflow-tasks" aria-label="Workflow findings">
          <h3>Verified evidence ({output.evidence_count})</h3>
          {output.passages.map((edge) => <figure key={edge.id}>
            <blockquote>{edge.excerpt}</blockquote>
            <figcaption><a href={edge.source_url} target="_blank" rel="noreferrer">{new URL(edge.source_url).hostname}</a>{edge.locator ? ` · ${edge.locator}` : ""}{edge.worker_role ? ` · ${edge.worker_role}` : ""}</figcaption>
          </figure>)}
          {output.limitations.length || output.unresolved_gaps.length ? <><h3>Limitations and gaps</h3>
            <ul>{[...new Set([...output.limitations, ...output.unresolved_gaps])].map((item) => <li key={item}>{item}</li>)}</ul></> : null}
          {output.contradictions.length ? <><h3>Conflicting observations</h3>
            <ul>{output.contradictions.map((item, index) => <li key={index}>{item.claim} · {item.rationale}</li>)}</ul></> : null}
        </section> : null}
      </article> : null}
    </section>
  )
}
