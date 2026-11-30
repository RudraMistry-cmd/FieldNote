import { useState } from "react"
import { projectRequest } from "./projects"
import type { ProjectDetail } from "./projects"
import { Button, Dialog } from "./ui"

export function ProjectMemory({ project, busy, run }: {
  project: ProjectDetail; busy: boolean; run: (action: () => Promise<void>, notice: string) => Promise<void>
}) {
  const [draft, setDraft] = useState("")
  const [editing, setEditing] = useState<ProjectDetail["memory"][number] | null>(null)
  const [deleting, setDeleting] = useState<ProjectDetail["memory"][number] | null>(null)
  const scope = `/${project.id}/memory`
  return <section className="project-section">
    <h3>Project memory</h3>
    <p>Saved notes can guide future research in this project. They need fresh evidence to support an answer.</p>
    <form className="project-convert" onSubmit={(event) => {
      event.preventDefault()
      if (draft.trim()) void run(async () => {
        if (editing) {
          await projectRequest(`${scope}/${editing.id}`, { method: "PATCH",
            body: JSON.stringify({ text: draft.trim(), updated_at: editing.updated_at }) })
        } else {
          await projectRequest(scope, { method: "POST", body: JSON.stringify({ text: draft.trim() }) })
        }
        setEditing(null)
        setDraft("")
      }, editing ? "Memory updated." : "Memory saved.")
    }}>
      <label>{editing ? "Correct memory" : "New memory"}
        <textarea rows={3} maxLength={8000} required value={draft} onChange={(event) => setDraft(event.target.value)} />
      </label>
      <div className="conversation-actions">
        <Button type="submit" variant="primary" disabled={busy}>{editing ? "Save correction" : "Save memory"}</Button>
        {editing ? <Button onClick={() => { setEditing(null); setDraft("") }}>Cancel correction</Button> : null}
      </div>
    </form>
    {project.memory.length ? <ul className="project-artifact-list">{project.memory.map((item) =>
      <li key={item.id}>
        <strong>{item.kind}</strong><p>{item.text}</p>
        <small>{item.provenance} · {new Date(item.updated_at).toLocaleDateString()}</small>
        <div className="conversation-actions">
          <Button disabled={busy} onClick={() => { setEditing(item); setDraft(item.text) }}>Correct</Button>
          <Button disabled={busy} onClick={() => setDeleting(item)}>Delete</Button>
        </div>
      </li>)}</ul> : <p className="project-empty">No project memory records yet.</p>}
    {deleting ? <Dialog title="Delete project memory" close={() => setDeleting(null)}>
      <p>Remove this record from future planning?</p>
      <div className="conversation-actions">
        <Button variant="primary" disabled={busy} onClick={() => void run(async () => {
          await projectRequest(`${scope}/${deleting.id}`, { method: "DELETE" })
          if (editing?.id === deleting.id) { setEditing(null); setDraft("") }
          setDeleting(null)
        }, "Memory deleted.")}>Delete memory</Button>
        <Button onClick={() => setDeleting(null)}>Cancel</Button>
      </div>
    </Dialog> : null}
  </section>
}
