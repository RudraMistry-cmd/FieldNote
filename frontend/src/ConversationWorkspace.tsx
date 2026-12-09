import { lazy, Suspense, useDeferredValue, useEffect, useId, useRef, useState } from "react"
import type { FormEvent } from "react"
import { conversationRequest } from "./conversations"
import type { Conversation, ConversationDetail, Message } from "./conversations"
import { Button, Dialog } from "./ui"
import { ContextContents, ConversationMemory } from "./ConversationMemory"
import { isRemoteWorkspace } from "./api"
import "./conversations.css"

const Markdown = lazy(() => import("react-markdown"))
const selectionKey = "fieldnote.conversation.v1"
const pending = (message: Message) => message.status === "queued" || message.status === "running"

function AssistantReply({ message, repeat }: { message: Message; repeat?: (reuse: boolean) => void }) {
  const urls = new Set(message.sources.map((source) => source.url))
  return <>
    <p role="status" className="conversation-stage">
      {message.reused ? "Reused evidence" : message.status}
      {pending(message) && message.progress ? ` · ${message.progress}` : ""}
    </p>
    {message.text ? (
      <div className="markdown">
        <Suspense fallback={<p>Loading answer…</p>}>
          <Markdown skipHtml components={{
            a: ({ href, children }) => href && urls.has(href)
              ? <a href={href} target="_blank" rel="noopener noreferrer">{children}</a>
              : <span>{children}</span>,
            img: () => null,
          }}>{message.text}</Markdown>
        </Suspense>
      </div>
    ) : null}
    {!pending(message) && message.status !== "completed" && message.progress ? <p>{message.progress}</p> : null}
    {message.diagnostic ? <details>
      <summary>Research diagnostic</summary>
      <p>{message.diagnostic.code} · {message.diagnostic.stage}</p>
    </details> : null}
    {urls.size ? <details><summary>Sources ({urls.size})</summary><ul>
      {[...urls].map((url) => <li key={url}><a href={url} target="_blank" rel="noopener noreferrer">{url}</a></li>)}
    </ul></details> : null}
    {message.context_used ? <details>
      <summary>Context used for planning</summary>
      <ContextContents context={message.context_used} />
    </details> : null}
    {repeat && !pending(message) ? <div className="conversation-actions">
      <Button onClick={() => repeat(false)}>Research again</Button>
      {urls.size ? <Button onClick={() => repeat(true)}>Reuse verified evidence</Button> : null}
    </div> : null}
  </>
}

export function ConversationWorkspace({ openSettings, initialConversationId }: { openSettings: () => void; initialConversationId?: string | null }) {
  const [selected, setSelected] = useState(() => initialConversationId ?? (isRemoteWorkspace ? null : localStorage.getItem(selectionKey)))
  const [detail, setDetail] = useState<ConversationDetail | null>(null)
  const [items, setItems] = useState<Conversation[]>([])
  const [query, setQuery] = useState("")
  const search = useDeferredValue(query)
  const [archived, setArchived] = useState(false)
  const [draft, setDraft] = useState("")
  const [error, setError] = useState("")
  const [refresh, setRefresh] = useState(0)
  const [busy, setBusy] = useState(false)
  const [action, setAction] = useState<"rename" | "delete" | null>(null)
  const [title, setTitle] = useState("")
  const [invalid, setInvalid] = useState(false)
  const [memoryOpen, setMemoryOpen] = useState(false)
  const [useMemory, setUseMemory] = useState(true)
  const questionId = useId()
  const draftInput = useRef<HTMLTextAreaElement>(null)
  const active = detail?.id === selected ? detail : null
  const researching = active?.messages.some(pending) ?? false

  useEffect(() => {
    if (initialConversationId && !isRemoteWorkspace) localStorage.setItem(selectionKey, initialConversationId)
  }, [initialConversationId])

  useEffect(() => {
    const controller = new AbortController()
    const params = new URLSearchParams({ q: search, archived: String(archived) })
    void conversationRequest<Conversation[]>(`?${params}`, { signal: controller.signal })
      .then((next) => { if (!controller.signal.aborted) setItems(next) })
      .catch((failure: Error) => { if (!controller.signal.aborted) setError(failure.message) })
    return () => controller.abort()
  }, [search, archived, refresh])

  useEffect(() => {
    if (!selected) return
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout>
    let retryAttempt = 0
    async function load() {
      try {
        const next = await conversationRequest<ConversationDetail>(`/${selected}`, { signal: controller.signal })
        if (controller.signal.aborted) return
        retryAttempt = 0
        setError("")
        setDetail(next)
        if (next.messages.some(pending)) timer = setTimeout(() => void load(), 3000)
      } catch (failure) {
        if (controller.signal.aborted) return
        const message = failure instanceof Error ? failure.message : "Conversation request failed."
        if (message === "This conversation is no longer available.") {
          setDetail(null)
          setError(message)
          if (!isRemoteWorkspace) localStorage.removeItem(selectionKey)
          setSelected((current) => current === selected ? null : current)
          return
        }
        setError(message)
        retryAttempt += 1
        if (retryAttempt <= 3) {
          const delay = Math.min(3000 * 2 ** (retryAttempt - 1), 12_000)
          timer = setTimeout(() => void load(), delay)
        }
      }
    }
    void load()
    return () => { controller.abort(); clearTimeout(timer) }
  }, [selected, refresh])

  function select(id: string | null) {
    setSelected(id)
    setDraft("")
    setInvalid(false)
    setError("")
    setMemoryOpen(false)
    setUseMemory(true)
    if (!isRemoteWorkspace) {
      if (id) localStorage.setItem(selectionKey, id)
      else localStorage.removeItem(selectionKey)
    }
  }

  async function perform(operation: () => Promise<void>) {
    setBusy(true)
    setError("")
    try {
      await operation()
      setRefresh((value) => value + 1)
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Conversation request failed.")
    } finally {
      setBusy(false)
    }
  }

  async function create(): Promise<Conversation> {
    const created = await conversationRequest<Conversation>("", { method: "POST", body: "{}" })
    select(created.id)
    setArchived(false)
    setQuery("")
    return created
  }

  function send(text: string, reuse = false) {
    void perform(async () => {
      const conversation = active ?? await create()
      if (!active) setDraft(text)
      const next = await conversationRequest<ConversationDetail>(`/${conversation.id}/messages`, {
        method: "POST", body: JSON.stringify({ text, reuse_verified: reuse, use_memory: useMemory }),
      })
      setDetail(next)
      setDraft("")
      setInvalid(false)
    })
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    if (draft.trim()) send(draft.trim())
    else { setInvalid(true); draftInput.current?.focus() }
  }

  function update(kind: "rename" | "archive" | "restore" | "delete") {
    if (!active) return
    void perform(async () => {
      const path = `/${active.id}`
      if (kind === "delete") {
        await conversationRequest(path, { method: "DELETE" })
        select(null)
      } else if (kind === "rename") {
        await conversationRequest(path, { method: "PATCH", body: JSON.stringify({ title }) })
      } else {
        await conversationRequest(`${path}/${kind}`, { method: "POST" })
        setArchived(kind === "archive")
      }
      setAction(null)
    })
  }

  return <div className="conversation-workspace">
    <nav className="conversation-index" aria-label="Conversations">
      <Button variant="primary" disabled={busy} onClick={() => void perform(async () => { await create() })}>New conversation</Button>
      <label>Find a conversation<input type="search" maxLength={200} value={query} onChange={(event) => setQuery(event.target.value)} /></label>
      <Button aria-pressed={archived} onClick={() => setArchived((value) => !value)}>{archived ? "Show active conversations" : "Show archives"}</Button>
      <ul>{items.map((item) => <li key={item.id}><Button disabled={busy} aria-current={item.id === selected ? "true" : undefined}
        onClick={() => select(item.id)}>{item.title}</Button></li>)}</ul>
      {items.length === 0 ? <p>{archived ? "No archived conversations." : "No matching conversations."}</p> : null}
    </nav>
    <section className="conversation-thread" aria-label="Conversation">
      <header className={`conversation-heading${active && active.title.length > 48 ? " conversation-heading--long" : ""}`}>
        <h1>{active?.title ?? "What are you looking into?"}</h1>
        {active ? <div className="conversation-actions">
          <Button disabled={busy} onClick={() => { setTitle(active.title); setAction("rename") }}>Rename</Button>
          <Button disabled={busy} onClick={() => update(active.archived ? "restore" : "archive")}>{active.archived ? "Restore" : "Archive"}</Button>
          <Button disabled={busy} onClick={() => setAction("delete")}>Delete</Button>
          <Button aria-expanded={memoryOpen} onClick={() => setMemoryOpen((open) => !open)}>Memory</Button>
        </div> : null}
      </header>
      {active && memoryOpen ? <ConversationMemory key={active.id} id={active.id} question={draft}
        enabled={useMemory} close={() => setMemoryOpen(false)} /> : null}
      <div aria-live="polite">{error ? <p className="model-error">{error}
        {error !== "This conversation is no longer available." ? <Button onClick={() => { setError(""); setRefresh((value) => value + 1) }}>Retry connection</Button> : null}
      </p> : null}</div>
      {selected && !active && !error ? <p role="status">Loading conversation…</p> : null}
      {active?.messages.length ? <ol className="conversation-messages">
        {active.messages.map((message, index) => {
          const lastReply = index === active.messages.length - 1 ? active.messages[index - 1] : undefined
          return <li key={message.id} className={`conversation-message conversation-message--${message.role}`}>
            <h2>{message.role === "user" ? "You" : "Fieldnote"}</h2>
            {message.role === "user" ? <p>{message.text}</p> : <AssistantReply message={message}
              repeat={!busy && !active.archived && lastReply?.text ? (reuse) => send(lastReply.text!, reuse) : undefined} />}
          </li>
        })}
      </ol> : <p>Ask a question to start. Follow the research here and inspect the sources in the reply.</p>}
      {active?.archived ? <p>Restore this conversation to continue.</p> : (
        <form className="conversation-composer" onSubmit={submit} aria-busy={busy}>
          <label htmlFor={questionId}>{active?.messages.length ? "Follow-up question" : "Research question"}</label>
          <textarea ref={draftInput} id={questionId} rows={3} maxLength={2000} value={draft} aria-invalid={invalid}
            aria-describedby={invalid ? `${questionId}-error` : undefined}
            onChange={(event) => { setDraft(event.target.value); setInvalid(false) }} />
          {invalid ? <p id={`${questionId}-error`} className="model-error">Enter a research question.</p> : null}
          {active?.messages.length ? <label className="context-check"><input type="checkbox" checked={useMemory}
            onChange={(event) => setUseMemory(event.target.checked)} /> Use saved context for this question</label> : null}
          <div className="conversation-actions">
            <Button variant="primary" type="submit" disabled={busy || researching || (!!selected && !active)}>Send question</Button>
            <Button onClick={openSettings}>Model settings</Button>
          </div>
        </form>
      )}
      {action ? <Dialog title={action === "rename" ? "Rename conversation" : "Delete conversation"} close={() => setAction(null)}>
        <form onSubmit={(event) => { event.preventDefault(); update(action) }} className="conversation-composer">
          {action === "rename" ? <label>Conversation title<input required maxLength={100} value={title} onChange={(event) => setTitle(event.target.value)} /></label>
            : <p>Delete this conversation and its messages? Linked research runs remain in investigation history.</p>}
          <div className="conversation-actions">
            <Button type="submit" variant="primary" disabled={busy || (action === "rename" && !title.trim())}>{action === "rename" ? "Save name" : "Delete conversation"}</Button>
            <Button onClick={() => setAction(null)}>Cancel</Button>
          </div>
          {error ? <p role="alert" className="model-error">{error}</p> : null}
        </form>
      </Dialog> : null}
    </section>
  </div>
}
