import { useEffect, useLayoutEffect, useRef, useState } from "react"
import type { FormEvent } from "react"
import {
  ArrowRight, ArrowUpRight, BookOpen, Braces, Clock3, FileText, Layers3, Menu,
  Monitor, Moon, PanelLeft, Plus, Settings2, Sun,
} from "lucide-react"
import { AnimatePresence, MotionConfig, motion } from "motion/react"
import { ModelSettings } from "./ModelSettings"
import { Report } from "./Report"
import { checkHealth, createJob, listJobs, readHistory, readJob, saveHistory } from "./research"
import type { ResearchJob, ResearchSession } from "./research"
import { Button, Dialog } from "./ui"

const examples = [
  {
    label: "Technical explainer",
    summary: "How do Python context variables work with asyncio?",
    question: "How do Python context variables propagate between asyncio tasks and threads? Explain with examples from the Python documentation.",
    Icon: Braces,
  },
  {
    label: "Side-by-side comparison",
    summary: "When should a small team choose SQLite or PostgreSQL?",
    question: "Compare SQLite and PostgreSQL for a small team's web app, including concurrency, backups, and operational overhead.",
    Icon: Layers3,
  },
  {
    label: "Document research",
    summary: "What changed in the W3C's WCAG 2.2 standard?",
    question: "What changed in WCAG 2.2, and which new success criteria affect keyboard users? Cite relevant sections from the W3C specification.",
    Icon: FileText,
  },
]

const themes = [
  { value: "dark", label: "Dark", Icon: Moon },
  { value: "light", label: "Light", Icon: Sun },
  { value: "light dark", label: "System", Icon: Monitor },
] as const
type Theme = typeof themes[number]["value"]
type Health = "checking" | "online" | "offline"

const healthLabels: Record<Health, string> = {
  checking: "Checking API",
  online: "API connected",
  offline: "API unavailable",
}

function currentTheme(): Theme {
  const saved = document.querySelector('meta[name="color-scheme"]')?.getAttribute("content")
  return themes.find(({ value }) => value === saved)?.value ?? "dark"
}

function Brand() {
  return (
    <div className="brand">
      <span className="brand-mark"><BookOpen aria-hidden="true" size={19} strokeWidth={2} /></span>
      <span>Fieldnote</span>
    </div>
  )
}

function Sidebar({ history, active, busy, newResearch, open, settings }: {
  history: ResearchSession[]
  active: string | undefined
  busy: boolean
  newResearch: () => void
  open: (session: ResearchSession) => void
  settings: () => void
}) {
  return (
    <nav className="sidebar-nav" aria-label="Research workspace navigation">
      <Button className="new-button" onClick={newResearch} disabled={busy}>
        <Plus aria-hidden="true" size={18} /> New research
      </Button>
      <div className="history">
        <h2><Clock3 aria-hidden="true" size={15} /> Recent research</h2>
        {history.length ? (
          <ul>
            {history.map((session) => (
              <li key={session.id}>
                <Button className="history-item" onClick={() => open(session)} disabled={busy}
                  aria-current={active === session.id ? "page" : undefined}>
                  <FileText aria-hidden="true" size={15} /> <span>{session.question}</span>
                </Button>
              </li>
            ))}
          </ul>
        ) : <p className="history-empty">Your submitted questions will appear here.</p>}
      </div>
      <div className="sidebar-footer">
        <Button className="settings-button" onClick={settings}>
          <Settings2 aria-hidden="true" size={17} /> Settings
        </Button>
      </div>
    </nav>
  )
}

function App() {
  const [theme, setTheme] = useState(currentTheme)
  const [history, setHistory] = useState(readHistory)
  const [sidebar, setSidebar] = useState(true)
  const [dialog, setDialog] = useState<"navigation" | "settings" | null>(null)
  const [health, setHealth] = useState<Health>("checking")
  const [question, setQuestion] = useState("")
  const [sending, setSending] = useState(false)
  const [submissionError, setSubmissionError] = useState<string | null>(null)
  const [active, setActive] = useState<ResearchSession | null>(null)
  const [job, setJob] = useState<ResearchJob | null>(null)
  const [statusError, setStatusError] = useState<string | null>(null)
  const [refreshCount, setRefreshCount] = useState(0)
  const main = useRef<HTMLElement>(null)
  const input = useRef<HTMLTextAreaElement>(null)
  const form = useRef<HTMLFormElement>(null)
  const focusNext = useRef(false)
  const activeId = active?.id

  useEffect(() => {
    const controller = new AbortController()
    const update = async () => {
      const online = await checkHealth(controller.signal)
      if (!controller.signal.aborted) setHealth(online ? "online" : "offline")
    }
    void update()
    const timer = window.setInterval(update, 15_000)
    return () => {
      controller.abort()
      window.clearInterval(timer)
    }
  }, [])

  useEffect(() => {
    if (!activeId) return
    const controller = new AbortController()
    let timer: number
    const poll = async () => {
      try {
        const next = await readJob(activeId, controller.signal)
        if (controller.signal.aborted) return
        setJob(next)
        if (next.status === "queued" || next.status === "running") {
          timer = window.setTimeout(poll, 1_500)
        }
      } catch (error) {
        if (!controller.signal.aborted) {
          setStatusError(error instanceof Error ? error.message : "The job status could not be retrieved.")
        }
      }
    }
    void poll()
    return () => {
      controller.abort()
      window.clearTimeout(timer)
    }
  }, [activeId, refreshCount])

  useEffect(() => saveHistory(history), [history])

  useEffect(() => {
    let active = true
    void listJobs().then((jobs) => {
      if (!active || !jobs.length) return
      setHistory((items) => {
        const serverSessions = jobs.map((item) => ({
          id: item.job_id,
          question: item.request.question,
          createdAt: item.created_at,
        }))
        const merged = [...serverSessions, ...items.filter((item) => !serverSessions.some((server) => server.id === item.id))]
        return merged.slice(0, 25)
      })
    }).catch(() => {
      // Local history remains available when the ephemeral job store is offline.
    })
    return () => { active = false }
  }, [])

  useLayoutEffect(() => {
    if (!focusNext.current) return
    focusNext.current = false
    if (activeId) main.current?.focus()
    else input.current?.focus()
  }, [activeId])

  function changeTheme(next: Theme) {
    document.querySelector('meta[name="color-scheme"]')?.setAttribute("content", next)
    setTheme(next)
    try {
      localStorage.setItem("fieldnote.color-scheme", next)
    } catch {
      // The selected theme still applies for the current visit.
    }
  }

  function openSession(session: ResearchSession) {
    setDialog(null)
    if (activeId === session.id) return
    focusNext.current = true
    setSubmissionError(null)
    setStatusError(null)
    setJob(null)
    setActive(session)
    window.scrollTo(0, 0)
  }

  function newResearch() {
    setDialog(null)
    setSubmissionError(null)
    setStatusError(null)
    setJob(null)
    setQuestion("")
    if (activeId) focusNext.current = true
    else requestAnimationFrame(() => input.current?.focus())
    setActive(null)
    window.scrollTo(0, 0)
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const query = question.trim()
    if (!query || sending) return
    setSubmissionError(null)
    setSending(true)
    try {
      const response = await createJob(query)
      const session = { id: response.job_id, question: query, createdAt: new Date().toISOString() }
      setHistory((items) => [session, ...items.filter((item) => item.id !== session.id)].slice(0, 25))
      openSession(session)
      setQuestion("")
    } catch (error) {
      setSubmissionError(error instanceof Error ? error.message : "The question could not be submitted.")
    } finally {
      setSending(false)
    }
  }

  const navigation = {
    history, active: activeId, busy: sending, newResearch, open: openSession,
    settings: () => setDialog("settings"),
  }

  return (
    <MotionConfig reducedMotion="user" transition={{ duration: 0.2, ease: [0.2, 0.65, 0.3, 1] }}>
      <a className="skip-link" href="#workspace">Skip to workspace</a>
      <div className="app-shell">
        <aside className="desktop-sidebar" aria-label="Research sidebar" id="desktop-sidebar" hidden={!sidebar}>
          <div className="sidebar-inner">
            <div className="rail-top">
              <Brand />
              <Button variant="icon" aria-label="Collapse sidebar" aria-controls="desktop-sidebar" aria-expanded={true} onClick={() => {
                setSidebar(false)
                requestAnimationFrame(() => document.getElementById("expand-sidebar")?.focus())
              }}><PanelLeft aria-hidden="true" size={17} /></Button>
            </div>
            <Sidebar {...navigation} />
          </div>
        </aside>
        <div className="workspace-shell">
          <header className="topbar">
            <div className="topbar-context">
              <Button variant="icon" className="mobile-menu" aria-label="Open research navigation"
                aria-haspopup="dialog" onClick={() => setDialog("navigation")}><Menu aria-hidden="true" size={20} /></Button>
              {!sidebar ? (
                <Button variant="icon" className="expand-sidebar" id="expand-sidebar" aria-label="Expand sidebar"
                  aria-controls="desktop-sidebar" aria-expanded={false}
                  onClick={() => {
                    setSidebar(true)
                    requestAnimationFrame(() => document.querySelector<HTMLButtonElement>('[aria-label="Collapse sidebar"]')?.focus())
                  }}><PanelLeft aria-hidden="true" size={18} /></Button>
              ) : null}
              <span className="mobile-brand">Fieldnote</span>
              <span className="workspace-label">{active ? "Research session" : "Research workspace"}</span>
            </div>
            <span className={`health health--${health}`} title="Local research API connection">
              <span aria-hidden="true" />{healthLabels[health]}
            </span>
          </header>
          <main ref={main} id="workspace" tabIndex={-1}>
            <AnimatePresence initial={false}>
              {active ? (
                <motion.div key={active.id} className="report-view" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}>
                  <Report session={active} job={job?.job_id === active.id ? job : null} error={statusError} refresh={() => {
                    setStatusError(null)
                    setRefreshCount((count) => count + 1)
                  }} />
                </motion.div>
              ) : (
                <motion.div key="new" className="composer-view" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}>
                  <header className="composer-heading">
                    <h1>What are you looking into?</h1>
                    <p>Start with a question, a comparison, or a document you want to understand.</p>
                  </header>
                  <form className="composer" ref={form} onSubmit={submit} aria-busy={sending}>
                    <label htmlFor="research-question">Research question</label>
                    <textarea id="research-question" ref={input} value={question}
                      placeholder="Ask a question or describe what you want to find out…"
                      onChange={(event) => setQuestion(event.target.value)}
                      onKeyDown={(event) => {
                        if (event.key === "Enter" && (event.ctrlKey || event.metaKey) && !event.nativeEvent.isComposing) {
                          event.preventDefault()
                          form.current?.requestSubmit()
                        }
                      }}
                      required readOnly={sending} rows={3} />
                    <div className="composer-actions">
                      <span className="keyboard-hint"><kbd>{/Mac|iPhone|iPad/.test(navigator.platform) ? "⌘" : "Ctrl"}</kbd><kbd>↵</kbd></span>
                      <Button variant="primary" type="submit" disabled={!question.trim() || sending}>
                        {sending ? "Submitting…" : "Start research"} <ArrowRight aria-hidden="true" size={17} />
                      </Button>
                    </div>
                  </form>
                  <div aria-live="polite" className="submission-message">
                    {submissionError ? <p className="submission-error">{submissionError} You can try submitting again.</p> : null}
                  </div>
                  <section className="examples" aria-labelledby="examples-heading">
                    <h2 id="examples-heading">Try an example</h2>
                    <div className="example-grid">
                      {examples.map(({ label, summary, question: prompt, Icon }) => (
                        <Button className="example" key={label} disabled={sending} onClick={() => {
                          setQuestion(prompt)
                          setSubmissionError(null)
                          input.current?.focus()
                        }}>
                          <span className="example-top"><Icon aria-hidden="true" size={17} /><ArrowUpRight aria-hidden="true" size={15} /></span>
                          <strong>{label}</strong>
                          <span className="example-summary">{summary}</span>
                        </Button>
                      ))}
                    </div>
                  </section>
                </motion.div>
              )}
            </AnimatePresence>
          </main>
        </div>
      </div>
      {dialog === "navigation" ? (
        <Dialog key="navigation" title="Fieldnote" placement="left" close={() => setDialog(null)}>
          <Sidebar {...navigation} />
        </Dialog>
      ) : null}
      {dialog === "settings" ? (
        <Dialog key="settings" title="Settings" close={() => setDialog(null)}>
          <div className="settings-content">
            <fieldset className="appearance">
              <legend>Appearance</legend>
              <div className="theme-options">
                {themes.map(({ value, label, Icon }) => (
                  <label key={value} className="theme-option">
                    <input type="radio" name="theme" checked={theme === value} onChange={() => changeTheme(value)} />
                    <span><Icon aria-hidden="true" size={18} />{label}</span>
                  </label>
                ))}
              </div>
            </fieldset>
            <ModelSettings />
          </div>
        </Dialog>
      ) : null}
    </MotionConfig>
  )
}

export default App
