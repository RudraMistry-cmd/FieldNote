import { useEffect, useState } from "react"
import type { FormEvent } from "react"
import { apiJson } from "./api"
import { Button, Dialog } from "./ui"
import "./monitors.css"

const endpoint = "/v1/monitors"
const kinds = ["source", "topic", "project", "regulatory", "organization"] as const
const labels = { source: "Source URL", topic: "Topic", project: "Project topic", regulatory: "Regulatory topic", organization: "Organization" }
type Kind = typeof kinds[number]
type Monitor = { id: string; title: string; target: string; next_at: string; paused: boolean; timezone: string; cadence: string; kind: Kind; minimum_changes: number }
type Observation = { url: string; excerpt: string; locator: string | null }
type Check = { id: string; due_at: string; status: string; added: Observation[]; removed: Observation[];
  job_id: string | null; observations: Observation[]; limitation: string | null; read: boolean; missed: number }

function scheduled(date: string, timezone: string): string {
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short", timeZone: timezone }).format(new Date(date))
}

function Excerpts({ title, items }: { title: string; items: Observation[] }) {
  if (!items.length) return null
  return <section className="monitor-excerpts">
    <h3>{title}</h3>
    <ul>{items.map((item, index) => <li key={`${item.url}/${index}`}>
      <blockquote>{item.excerpt}</blockquote>
      <a href={item.url} target="_blank" rel="noopener noreferrer">{new URL(item.url).hostname}{item.locator ? ` · ${item.locator}` : ""}</a>
    </li>)}</ul>
  </section>
}

export function MonitorWorkspace() {
  const [monitors, setMonitors] = useState<Monitor[] | null>(null)
  const [projects, setProjects] = useState<{ id: string; title: string }[]>([])
  const [selected, setSelected] = useState<string | null>(null)
  const [checks, setChecks] = useState<Check[] | null>(null)
  const [formOpen, setFormOpen] = useState(false)
  const [kind, setKind] = useState<Kind>("source")
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  const [confirm, setConfirm] = useState(false)
  const [counter, setCounter] = useState(0)
  const active = monitors?.find((item) => item.id === selected)

  useEffect(() => {
    const controller = new AbortController()
    const refresh = () => void apiJson<Monitor[]>(endpoint, { signal: controller.signal })
      .then(setMonitors).catch((failure: Error) => { if (!controller.signal.aborted) setError(failure.message) })
    refresh()
    const id = window.setInterval(refresh, 15_000)
    return () => { controller.abort(); window.clearInterval(id) }
  }, [counter])

  useEffect(() => {
    if (!selected) return
    const controller = new AbortController()
    const refresh = () => void apiJson<Check[]>(`${endpoint}/${selected}/checks`, { signal: controller.signal })
      .then((list) => { if (!controller.signal.aborted) setChecks(list) })
      .catch((failure: Error) => { if (!controller.signal.aborted) setError(failure.message) })
    refresh()
    const id = window.setInterval(refresh, 4000)
    return () => { controller.abort(); window.clearInterval(id) }
  }, [selected, counter])

  useEffect(() => {
    if (!formOpen) return
    const controller = new AbortController()
    void apiJson<{ id: string; title: string }[]>("/v1/projects", { signal: controller.signal })
      .then(setProjects).catch((failure: Error) => { if (!controller.signal.aborted) setError(failure.message) })
    return () => controller.abort()
  }, [formOpen])

  function select(id: string | null) {
    setSelected(id)
    setChecks(null)
    setError("")
  }

  async function perform(operation: () => Promise<void>) {
    setError("")
    setBusy(true)
    try { await operation(); setCounter((value) => value + 1) }
    catch (failure) { setError(failure instanceof Error ? failure.message : "The monitor request failed.") }
    finally { setBusy(false) }
  }

  function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    void perform(async () => {
      const created = await apiJson<Monitor>(endpoint, {
        method: "POST",
        body: JSON.stringify({ title: form.get("title"), kind, target: form.get("target"), cadence: form.get("cadence"),
          timezone: form.get("timezone"), project_id: form.get("project") || null, opted_in: form.has("consent"),
          minimum_changes: Number(form.get("minimum_changes")) }),
      })
      select(created.id)
      setFormOpen(false)
    })
  }

  return <section className="monitor-workspace" aria-labelledby="monitor-heading">
    <header className="conversation-heading">
      <h1 id="monitor-heading">Monitors</h1>
      <div className="conversation-actions">
        <Button variant="primary" aria-expanded={formOpen} onClick={() => { setError(""); setFormOpen((open) => !open) }}>
          {formOpen ? "Close setup" : "New monitor"}
        </Button>
        <Button onClick={() => { setError(""); setCounter((value) => value + 1) }}>Refresh</Button>
      </div>
    </header>
    {error ? <p className="model-error" role="alert">{error}</p> : null}
    {formOpen ? <form className="conversation-composer monitor-form" aria-label="New monitor" onSubmit={create} aria-busy={busy}>
      <label>Name<input name="title" required minLength={3} maxLength={120} /></label>
      <label>Scope<select name="kind" value={kind} onChange={(event) => setKind(event.target.value as Kind)}>
        {kinds.map((value) => <option key={value} value={value}>{labels[value]}</option>)}
      </select></label>
      <label>{labels[kind]}<input key={kind} name="target" type={kind === "source" ? "url" : "text"} required minLength={3} maxLength={400} /></label>
      {kind === "source" ? <p>Use a public URL without a query string or fragment.</p> : null}
      <label>Project<select name="project" required={kind === "project"} defaultValue="">
        <option value="">{kind === "project" ? "Choose a project" : "Personal workspace"}</option>
        {projects.map((project) => <option key={project.id} value={project.id}>{project.title}</option>)}
      </select></label>
      <label>Frequency<select name="cadence" defaultValue="weekly"><option value="daily">Daily</option><option value="weekly">Weekly</option></select></label>
      <label>Time zone<input name="timezone" required defaultValue={Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC"} maxLength={80} /></label>
      <label>Passages changed before an alert<input name="minimum_changes" type="number" defaultValue={1} min={1} max={10} required /></label>
      <p>{kind === "source" ? "Each check retrieves one document." : "Each check uses local Ollama and keyless search, with up to two searches and two page fetches."}</p>
      <label className="context-check"><input name="consent" type="checkbox" required /> Allow unattended checks while the backend runs</label>
      <Button type="submit" variant="primary" disabled={busy}>Start monitoring</Button>
    </form> : null}
    {monitors === null && !error ? <p role="status">Loading monitors…</p> : null}
    {monitors?.length === 0 ? <p>No monitors yet. A new monitor checks immediately and retains the result as a baseline.</p> : null}
    {monitors?.length ? <nav aria-label="Saved monitors" className="conversation-actions monitor-list">
      {monitors.map((monitor) => <Button key={monitor.id} aria-pressed={monitor.id === selected}
        onClick={() => select(monitor.id)}>{monitor.title}{monitor.paused ? " · Paused" : ""}</Button>)}
    </nav> : null}
    {active ? <article className="context-section">
      <h2>{active.title}</h2>
      <p>{active.target}</p>
      <p>{active.paused ? "Paused" : `Next check ${scheduled(active.next_at, active.timezone)}`} · {active.timezone} · {active.cadence}</p>
      <p>Alert threshold {active.minimum_changes} {active.minimum_changes === 1 ? "passage" : "passages"}</p>
      <div className="conversation-actions">
        <Button disabled={busy} onClick={() => void perform(async () => {
          await apiJson(`${endpoint}/${active.id}`, { method: "PATCH", body: JSON.stringify({ paused: !active.paused }) })
        })}>{active.paused ? "Resume monitor" : "Pause monitor"}</Button>
        <Button disabled={busy} onClick={() => setConfirm(true)}>Delete monitor</Button>
      </div>
      {checks === null ? <p role="status">Loading check history…</p> : null}
      {checks?.length === 0 ? <p>Waiting for the first check.</p> : null}
      {checks?.map((check) => <details key={check.id} className="context-section">
        <summary>{check.status === "changed" ? (check.read ? "Change briefing" : "New change briefing") : check.status}
          {" · "}{scheduled(check.due_at, active.timezone)}</summary>
        {check.missed ? <p>Skipped {check.missed} earlier scheduled checks and caught up on the latest.</p> : null}
        {check.limitation ? <p>{check.limitation}</p> : null}
        {check.job_id ? <p className="monitor-job">Research run {check.job_id}</p> : null}
        <Excerpts title="Added passages" items={check.added} />
        <Excerpts title="Passages absent in the latest check" items={check.removed} />
        <Excerpts title="Retained observations" items={check.observations} />
        {check.status === "changed" && !check.read ? <Button disabled={busy} onClick={() => void perform(async () => {
          await apiJson(`${endpoint}/${active.id}/checks/${check.id}/read`, { method: "POST" })
        })}>Mark as read</Button> : null}
      </details>)}
    </article> : null}
    {confirm && active ? <Dialog title="Delete monitor" close={() => setConfirm(false)}>
      <p>Delete this schedule and its check history?</p>
      <div className="conversation-actions">
        <Button disabled={busy} onClick={() => void perform(async () => {
          await apiJson(`${endpoint}/${active.id}`, { method: "DELETE" })
          setConfirm(false)
          select(null)
        })}>Delete monitor</Button>
        <Button onClick={() => setConfirm(false)}>Cancel</Button>
      </div>
      {error ? <p className="model-error" role="alert">{error}</p> : null}
    </Dialog> : null}
  </section>
}
