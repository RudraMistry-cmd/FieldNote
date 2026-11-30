import { useEffect, useState } from "react"
import { conversationRequest } from "./conversations"
import type { ContextItem, PlanningContext, SummaryRevision } from "./conversations"
import { Button } from "./ui"

function ContextList({ title, items }: { title: string; items: ContextItem[] }) {
  if (!items.length) return null
  return <section className="context-section">
    <h3>{title}</h3>
    <ul>{items.map((item, index) => <li key={`${item.id}/${index}`}>
      <small>{[item.provenance, item.status, item.recorded_at ? new Date(item.recorded_at).toLocaleDateString() : null]
        .filter(Boolean).join(" · ")}</small>
      <p>{item.text}</p>
      {item.source_urls.map((url) => <a key={url} href={url} target="_blank" rel="noopener noreferrer">Original source</a>)}
    </li>)}</ul>
  </section>
}

export function ContextContents({ context }: { context: PlanningContext }) {
  return <>
    {!context.summary && !context.recent.length && !context.project.length && !context.evidence.length
      ? <p>No prior memory context was supplied.</p> : null}
    <ContextList title="Summary" items={context.summary ? [context.summary] : []} />
    <ContextList title="Recent messages" items={context.recent} />
    <ContextList title="Project references" items={context.project} />
    <ContextList title="Historical passages" items={context.evidence} />
  </>
}

export function ConversationMemory({ id, question, enabled, close }: {
  id: string; question: string; enabled: boolean; close: () => void
}) {
  const [history, setHistory] = useState<SummaryRevision[] | null>(null)
  const [preview, setPreview] = useState<PlanningContext | null>(null)
  const [draft, setDraft] = useState("")
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const path = `/${id}`
  const latest = history?.[0]

  useEffect(() => {
    const controller = new AbortController()
    void conversationRequest<SummaryRevision[]>(`${path}/summaries`, { signal: controller.signal })
      .then(setHistory).catch((failure: Error) => { if (!controller.signal.aborted) setError(failure.message) })
    return () => controller.abort()
  }, [path])

  async function update(operation: () => Promise<void>) {
    setBusy(true)
    setError("")
    try { await operation() }
    catch (failure) { setError(failure instanceof Error ? failure.message : "Cannot update conversation memory.") }
    finally { setBusy(false) }
  }

  function change(method: "PATCH" | "DELETE" | "POST") {
    void update(async () => {
      const endpoint = method === "POST" ? "/summaries/rebuild"
        : method === "DELETE" ? `/summary?revision=${latest?.revision}` : "/summary"
      await conversationRequest(path + endpoint, { method, body: method === "PATCH"
        ? JSON.stringify({ revision: latest?.revision, text: draft.trim() }) : undefined })
      setHistory(await conversationRequest<SummaryRevision[]>(`${path}/summaries`))
      setConfirmDelete(false)
      setDraft("")
      setPreview(null)
    })
  }

  return <section className="context-section" aria-label="Conversation memory">
    <div className="conversation-actions">
      <Button onClick={close}>Close memory</Button>
      <Button disabled={busy} onClick={() => change("POST")}>Rebuild summary</Button>
      <Button disabled={busy || !question.trim()} onClick={() => void update(async () => {
        setPreview(await conversationRequest<PlanningContext>(`${path}/context`, {
          method: "POST", body: JSON.stringify({ question: question.trim(), use_memory: enabled }),
        }))
      })}>Preview context for draft</Button>
    </div>
    {error ? <p role="alert" className="model-error">{error}</p> : null}
    {history === null && !error ? <p role="status">Loading memory…</p> : null}
    {history?.length === 0 || latest?.mode === "deleted" ? <p>No summary is in use.</p> : null}
    {latest && latest.mode !== "deleted" ? <>
      <ContextList title="Current summary" items={latest.items} />
      <form className="conversation-composer" onSubmit={(event) => { event.preventDefault(); if (draft.trim()) change("PATCH") }}>
        <label>Correct the summary<textarea required rows={2} maxLength={1200} value={draft}
          onChange={(event) => setDraft(event.target.value)} /></label>
        <div className="conversation-actions">
          <Button variant="primary" type="submit" disabled={busy}>Save correction</Button>
          <Button onClick={() => setConfirmDelete(true)} disabled={busy}>Delete summary</Button>
        </div>
      </form>
      {confirmDelete ? <div role="group" aria-label="Confirm summary deletion">
        <p>Delete all summary revisions? Conversation messages and saved research remain.</p>
        <div className="conversation-actions">
          <Button disabled={busy} onClick={() => change("DELETE")}>Delete all revisions</Button>
          <Button onClick={() => setConfirmDelete(false)}>Cancel</Button>
        </div>
      </div> : null}
    </> : null}
    {history && history.length > 1 ? <details>
      <summary>Earlier revisions ({history.length - 1})</summary>
      {history.slice(1).map((item) => <ContextList key={item.revision} title={`Revision ${item.revision} · ${item.mode}`} items={item.items} />)}
    </details> : null}
    {preview ? <section className="context-section" aria-label="Draft context">
      <p>Preview from saved context at the time you requested it.</p>
      <ContextContents context={preview} />
    </section> : null}
  </section>
}
