import { useEffect, useId, useState } from "react"
import { ArrowLeft, BookOpen, FileText, FolderKanban, MessageSquare, Plus, Save, Trash2 } from "lucide-react"
import { projectRequest } from "./projects"
import type { Project, ProjectDetail } from "./projects"
import { conversationRequest } from "./conversations"
import type { Conversation } from "./conversations"
import { Button } from "./ui"
import { ProjectMemory } from "./ProjectMemory"
import "./projects.css"

type Tab = "overview" | "conversations" | "sources" | "findings" | "notes" | "memory"

export function ProjectWorkspace({ onBack, onOpenConversation }: { onBack: () => void; onOpenConversation: (id: string) => void }) {
  const [projects, setProjects] = useState<Project[]>([])
  const [selected, setSelected] = useState<string | null>(null)
  const [detail, setDetail] = useState<ProjectDetail | null>(null)
  const [tab, setTab] = useState<Tab>("overview")
  const [title, setTitle] = useState("")
  const [description, setDescription] = useState("")
  const [instructions, setInstructions] = useState("")
  const noteTitle = "Research note"
  const [noteText, setNoteText] = useState("")
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [convertId, setConvertId] = useState("")
  const [projectQuestion, setProjectQuestion] = useState("")
  const [useProjectMemory, setUseProjectMemory] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")
  const [confirmDelete, setConfirmDelete] = useState(false)
  const instructionsId = useId()
  const noteId = useId()

  async function loadList() {
    const next = await projectRequest<Project[]>("")
    setProjects(next)
    if (!selected && next[0]) setSelected(next[0].id)
  }
  async function loadDetail(id: string) {
    const next = await projectRequest<ProjectDetail>(`/${id}`)
    setDetail(next); setTitle(next.title); setDescription(next.description); setInstructions(next.instructions)
  }
  useEffect(() => { void loadList().catch((failure: Error) => setError(failure.message)) }, [])
  useEffect(() => { if (selected) void loadDetail(selected).catch((failure: Error) => setError(failure.message)) }, [selected])

  async function action(operation: () => Promise<void>, success?: string, reloadSelected = true) {
    setBusy(true); setError(""); setNotice("")
    try { await operation(); if (success) setNotice(success); await loadList(); if (reloadSelected && selected) await loadDetail(selected) }
    catch (failure) { setError(failure instanceof Error ? failure.message : "Project action failed.") }
    finally { setBusy(false) }
  }
  async function create() {
    if (!title.trim()) return
    await action(async () => {
      const created = await projectRequest<Project>("", { method: "POST", body: JSON.stringify({ title: title.trim(), description: description.trim(), instructions: instructions.trim() }) })
      setSelected(created.id); setTab("overview")
    }, "Project created.")
  }
  async function saveInstructions() {
    if (!detail) return
    await action(async () => { await projectRequest(`/${detail.id}/instructions`, { method: "PUT", body: JSON.stringify({ text: instructions }) }) }, "Instructions saved.")
  }
  async function addNote() {
    if (!detail || !noteText.trim()) return
    await action(async () => { await projectRequest(`/${detail.id}/notes`, { method: "POST", body: JSON.stringify({ title: noteTitle, text: noteText }) }); setNoteText("") }, "Note saved.")
  }
  async function loadConversations() {
    const next = await conversationRequest<Conversation[]>("?archived=false&limit=100")
    setConversations(next)
  }
  async function convert() {
    if (!detail || !convertId) return
    await action(async () => { await projectRequest(`/${detail.id}/convert`, { method: "POST", body: JSON.stringify({ conversation_id: convertId, include_sources: true, include_findings: true, include_instructions: false }) }) }, "Conversation selectively imported with provenance.")
  }
  async function startProjectConversation() {
    if (!detail || !projectQuestion.trim()) return
    await action(async () => {
      const conversation = await conversationRequest<Conversation>("", { method: "POST", body: JSON.stringify({ title: `${detail.title} conversation` }) })
      await conversationRequest(`/${conversation.id}/messages`, { method: "POST", body: JSON.stringify({
        text: projectQuestion.trim(), project_id: detail.id, use_memory: useProjectMemory,
      }) })
      setProjectQuestion("")
    }, "Project conversation started.")
  }
  function selectTab(next: Tab) {
    setTab(next)
    if (next === "conversations") void loadConversations().catch((failure: Error) => setError(failure.message))
  }
  async function deleteProject() {
    if (!detail) return
    await action(async () => {
      await projectRequest(`/${detail.id}`, { method: "DELETE" })
      setSelected(null); setDetail(null); setConfirmDelete(false)
      setTitle(""); setDescription(""); setInstructions("")
    }, "Project deleted; its memory and artifacts were removed.", false)
  }

  return <div className="project-workspace">
    <header className="project-topbar">
      <Button variant="quiet" onClick={onBack}><ArrowLeft aria-hidden="true" size={17} /> Global conversations</Button>
      <span className="project-context-label"><FolderKanban aria-hidden="true" size={17} /> Projects</span>
    </header>
    <div className="project-layout">
      <aside className="project-index" aria-label="Projects">
        <div className="project-index-heading"><h1>Projects</h1><Button variant="icon" aria-label="Create project" title="Create project" onClick={() => { setSelected(null); setDetail(null); setTitle(""); setDescription(""); setInstructions("") }}><Plus aria-hidden="true" size={18} /></Button></div>
        <p className="project-help">Keep related questions, evidence, and notes together.</p>
        <ul>{projects.map((item) => <li key={item.id}><Button aria-current={item.id === selected ? "page" : undefined} onClick={() => setSelected(item.id)}>{item.title}<small>{item.conversation_count} conversations · {item.source_count} sources</small></Button></li>)}</ul>
        {!projects.length ? <p className="project-empty">No projects yet. Create one to begin a scoped workspace.</p> : null}
        <Button variant="secondary" onClick={() => { setSelected(null); setDetail(null); setTitle(""); setDescription(""); setInstructions("") }}><Plus aria-hidden="true" size={16} /> New project</Button>
      </aside>
      <main className="project-main" aria-live="polite">
        {error ? <div className="project-alert" role="alert">{error}<Button onClick={() => { setError(""); void loadList() }}>Retry</Button></div> : null}
        {notice ? <p className="project-notice" role="status">{notice}</p> : null}
        {!detail ? <section className="project-create" aria-labelledby="project-create-heading">
          <span className="eyebrow">New project workspace</span><h2 id="project-create-heading">A clear place for a line of inquiry.</h2>
          <p>Projects keep their own instructions, conversations, evidence, findings, notes, and memory. Global conversations remain separate.</p>
          <form onSubmit={(event) => { event.preventDefault(); void create() }}>
            <label htmlFor="project-title">Project name<input id="project-title" maxLength={120} required value={title} onChange={(event) => setTitle(event.target.value)} placeholder="e.g. Async systems" /></label>
            <label htmlFor="project-description">Description<input id="project-description" maxLength={1000} value={description} onChange={(event) => setDescription(event.target.value)} placeholder="What belongs in this workspace?" /></label>
            <label htmlFor="project-instructions">Project instructions<textarea id="project-instructions" maxLength={8000} rows={4} value={instructions} onChange={(event) => setInstructions(event.target.value)} placeholder="Preferred sources, scope, or style…" /></label>
            <Button type="submit" variant="primary" disabled={busy || !title.trim()}><Plus aria-hidden="true" size={17} /> Create project</Button>
          </form>
        </section> : <>
          <header className="project-header"><div><span className="eyebrow">Project workspace</span><h2>{detail.title}</h2><p>{detail.description || "A focused Fieldnote workspace."}</p></div><div className="project-header-actions"><Button variant="secondary" onClick={() => void action(async () => { await projectRequest(`/${detail.id}`, { method: "PATCH", body: JSON.stringify({ title, description }) }) }, "Project details saved.")} disabled={busy}><Save aria-hidden="true" size={16} /> Save details</Button><Button variant="quiet" onClick={() => setConfirmDelete(true)} disabled={busy}><Trash2 aria-hidden="true" size={16} /> Delete</Button></div></header>
          <nav className="project-tabs" aria-label="Project sections">{(["overview", "conversations", "sources", "findings", "notes", "memory"] as Tab[]).map((item) => <Button key={item} aria-current={tab === item ? "page" : undefined} onClick={() => selectTab(item)}>{item[0].toUpperCase() + item.slice(1)}</Button>)}</nav>
          {tab === "overview" ? <section className="project-overview"><div className="project-stats"><div><strong>{detail.conversation_count}</strong><span>Conversations</span></div><div><strong>{detail.source_count}</strong><span>Pinned sources</span></div><div><strong>{detail.finding_count}</strong><span>Saved findings</span></div><div><strong>{detail.note_count}</strong><span>Notes</span></div></div><div className="project-panels"><article><h3>Instructions</h3><label htmlFor={instructionsId} className="sr-only">Project instructions</label><textarea id={instructionsId} rows={7} maxLength={8000} value={instructions} onChange={(event) => setInstructions(event.target.value)} /><Button variant="primary" onClick={() => void saveInstructions()} disabled={busy}><Save aria-hidden="true" size={16} /> Save instructions</Button></article><article><h3>Recent activity</h3>{detail.research_runs.length ? <p>{detail.research_runs.length} research run(s) are linked to this project.</p> : <p className="project-empty">Research runs linked from project conversations will appear here.</p>}<p className="project-meta">Project context is bounded and treated as untrusted reference data by the research engine.</p></article></div></section> : null}
          {tab === "conversations" ? <section className="project-section"><h3><MessageSquare aria-hidden="true" size={18} /> Project conversations</h3><p>Global conversations remain preserved. New questions receive bounded project context; conversion records exactly what was imported.</p><form className="project-convert" onSubmit={(event) => { event.preventDefault(); void startProjectConversation() }}><label htmlFor="project-question">Start a project conversation<textarea id="project-question" rows={3} maxLength={2000} value={projectQuestion} onChange={(event) => setProjectQuestion(event.target.value)} placeholder="Ask a question inside this project…" /></label><Button variant="primary" type="submit" disabled={busy || !projectQuestion.trim()}>Start research</Button></form><div className="project-convert"><label htmlFor="convert-conversation">Convert an existing conversation<select id="convert-conversation" value={convertId} onFocus={() => void loadConversations()} onChange={(event) => setConvertId(event.target.value)}><option value="">Choose a conversation…</option>{conversations.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}</select></label><Button variant="primary" onClick={() => void convert()} disabled={busy || !convertId}>Import selected evidence</Button></div>{detail.conversations.length ? <ul className="project-list">{detail.conversations.map((item) => <li key={item.conversation_id}><MessageSquare aria-hidden="true" size={16} /><div><Button variant="quiet" onClick={() => onOpenConversation(item.conversation_id)} aria-label={`Open project conversation: ${item.title || `Conversation ${item.conversation_id.slice(0, 8)}`}`}>{item.title || `Conversation ${item.conversation_id.slice(0, 8)}`}</Button><small>{item.provenance}</small></div></li>)}</ul> : <p className="project-empty">No conversations are attached yet.</p>}</section> : null}
          {tab === "sources" ? <section className="project-section"><h3><BookOpen aria-hidden="true" size={18} /> Pinned sources</h3>{detail.sources.length ? <ul className="project-artifact-list">{detail.sources.map((item) => <li key={item.id}><a href={item.url} target="_blank" rel="noopener noreferrer">{item.title}</a><small>{item.domain}</small>{item.excerpt ? <blockquote>{item.excerpt}</blockquote> : null}</li>)}</ul> : <p className="project-empty">No pinned sources yet. Pin evidence from a linked research result.</p>}</section> : null}
          {tab === "findings" ? <section className="project-section"><h3><FileText aria-hidden="true" size={18} /> Saved findings</h3>{detail.findings.length ? <ul className="project-artifact-list">{detail.findings.map((item) => <li key={item.id}><strong>{item.claim}</strong><span className={`evidence-badge evidence-${item.status}`}>{item.status}</span><small>{item.provenance}</small></li>)}</ul> : <p className="project-empty">No saved findings yet.</p>}</section> : null}
          {tab === "notes" ? <section className="project-section"><h3>Project notes</h3><form className="project-note-form" onSubmit={(event) => { event.preventDefault(); void addNote() }}><label htmlFor={noteId}>New note<textarea id={noteId} rows={4} maxLength={20000} value={noteText} onChange={(event) => setNoteText(event.target.value)} placeholder="Capture a user-authored note…" /></label><Button type="submit" variant="primary" disabled={busy || !noteText.trim()}><Plus aria-hidden="true" size={16} /> Add note</Button></form>{detail.notes.length ? <ul className="project-artifact-list">{detail.notes.map((item) => <li key={item.id}><strong>{item.title}</strong><p>{item.text}</p><small>User-authored · updated {new Date(item.updated_at).toLocaleString()}</small></li>)}</ul> : <p className="project-empty">No notes yet.</p>}</section> : null}
          {tab === "conversations" ? <label className="project-memory-check"><input type="checkbox" checked={useProjectMemory}
            onChange={(event) => setUseProjectMemory(event.target.checked)} /> Use saved project context for new research</label> : null}
          {tab === "memory" ? <ProjectMemory key={detail.id} project={detail} busy={busy} run={action} /> : null}
        </>}
        {confirmDelete && detail ? <div className="project-confirm" role="alertdialog" aria-modal="true" aria-labelledby="delete-project-heading"><h3 id="delete-project-heading">Delete this project?</h3><p>Project memory, notes, pins, findings, and links will be removed. Research runs remain in global history.</p><div><Button variant="primary" onClick={() => void deleteProject()} disabled={busy}>Delete project</Button><Button onClick={() => setConfirmDelete(false)}>Cancel</Button></div></div> : null}
      </main>
    </div>
  </div>
}
