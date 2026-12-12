import { lazy, Suspense, useEffect, useId, useLayoutEffect, useRef, useState } from "react"
import type { FormEvent, KeyboardEvent, PointerEvent } from "react"
import {
  Archive, ArrowRight, ArrowUpRight, Braces, ChevronDown, Clock3, FileText, Layers3, Menu, MoreHorizontal, Pencil, RotateCcw, Search, SlidersHorizontal,
  Monitor, Moon, PanelLeft, Plus, Settings2, Sun, Trash2,
} from "lucide-react"
import { AnimatePresence, MotionConfig, motion, useReducedMotion } from "motion/react"
import { ModelSettings } from "./ModelSettings"
import { ConversationWorkspace } from "./ConversationWorkspace"
import { ProjectWorkspace } from "./ProjectWorkspace"
import { WorkflowWorkspace } from "./WorkflowWorkspace"
import { MonitorWorkspace } from "./MonitorWorkspace"
import { WorkspaceAccess } from "./WorkspaceAccess"
import { AttachmentBar } from "./AttachmentBar"
import { hasWorkspaceAccess, isRemoteWorkspace, setWorkspaceAccess } from "./api"
import { Report } from "./Report"
import { archiveJob, checkHealth, createJob, deleteJob, listJobs, readHistory, readJob, renameJob, restoreJob, saveHistory } from "./research"
import type { AttachmentInput, ResearchJob, ResearchSession } from "./research"
import { Button, Dialog } from "./ui"
import { formatDate, questionDetails, readPreferredLanguage, readPreferredReportLanguage, readingLevels,
  reportLanguages, savePreferredLanguage, savePreferredReportLanguage, searchLanguages } from "./presentation"
import type { ReadingLevel } from "./presentation"

const EvidenceWorkspace = lazy(async () => ({ default: (await import("./EvidenceWorkspace")).EvidenceWorkspace }))
const AnalysisWorkspace = lazy(async () => ({ default: (await import("./AnalysisWorkspace")).AnalysisWorkspace }))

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
  return themes.find(({ value }) => value === saved)?.value ?? "light"
}

const settingsTabs = [
  { id: "appearance", label: "Appearance", Icon: Sun },
  { id: "model", label: "Research model", Icon: Settings2 },
] as const

type SettingsTab = typeof settingsTabs[number]["id"]
const mobileSettingsLayout = "(max-width: 560px)"

function WorkspaceSettings({ initialTab, theme, changeTheme }: {
  initialTab: SettingsTab
  theme: Theme
  changeTheme: (theme: Theme) => void
}) {
  const [selected, setSelected] = useState(initialTab)
  const [horizontal, setHorizontal] = useState(() => window.matchMedia(mobileSettingsLayout).matches)
  const tablist = useRef<HTMLDivElement>(null)
  const settingsContent = useRef<HTMLDivElement>(null)
  const id = useId()

  useEffect(() => {
    const media = window.matchMedia(mobileSettingsLayout)
    const update = () => setHorizontal(media.matches)
    update()
    media.addEventListener("change", update)
    return () => media.removeEventListener("change", update)
  }, [])

  useLayoutEffect(() => {
    settingsContent.current?.scrollTo(0, 0)
  }, [selected])

  function navigateTabs(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    const next = horizontal ? "ArrowRight" : "ArrowDown"
    const previous = horizontal ? "ArrowLeft" : "ArrowUp"
    let target: number
    switch (event.key) {
      case next: target = (index + 1) % settingsTabs.length; break
      case previous: target = (index + settingsTabs.length - 1) % settingsTabs.length; break
      case "Home": target = 0; break
      case "End": target = settingsTabs.length - 1; break
      default: return
    }
    event.preventDefault()
    setSelected(settingsTabs[target].id)
    tablist.current?.querySelectorAll<HTMLButtonElement>('[role="tab"]')[target]?.focus()
  }

  return (
    <div className="settings-content">
      <div className="settings-index" ref={tablist} role="tablist" aria-label="Settings sections"
        aria-orientation={horizontal ? "horizontal" : "vertical"}>
        {settingsTabs.map(({ id: tab, label, Icon }, index) => (
          <Button className="settings-tab" key={tab} role="tab" id={id + "-" + tab}
            aria-selected={selected === tab} tabIndex={selected === tab ? 0 : -1}
            onClick={() => setSelected(tab)} onKeyDown={(event) => navigateTabs(event, index)}>
            <Icon aria-hidden="true" size={17} /> {label}
          </Button>
        ))}
      </div>
      <div className="settings-sections" ref={settingsContent}>
        <AnimatePresence mode="wait" initial={false}>
          {selected === "appearance" ? (
            <motion.div key="appearance" role="tabpanel" aria-labelledby={id + "-appearance"}
              initial={{ opacity: 0, x: 8 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -8 }}>
              <fieldset className="appearance">
                <legend>Appearance</legend>
                <p className="settings-hint">Choose how Fieldnote looks on this device.</p>
                <div className="theme-options">
                  {themes.map(({ value, label, Icon }) => (
                    <label key={value} className="theme-option">
                      <input type="radio" name="theme" checked={theme === value} onChange={() => changeTheme(value)} />
                      <span><Icon aria-hidden="true" size={18} />{label}</span>
                    </label>
                  ))}
                </div>
              </fieldset>
            </motion.div>
          ) : (
            <motion.div key="model" role="tabpanel" aria-labelledby={id + "-model"}
              initial={{ opacity: 0, x: 8 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -8 }}>
              <ModelSettings />
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  )
}

function Brand() {
  return (
    <span className="brand">
      <img src={`${import.meta.env.BASE_URL}fieldnote-icon.png`} alt="" width={36} height={36} />
      <span>Fieldnote</span>
    </span>
  )
}

function Sidebar({ history, active, busy, health, newResearch, open, settings, rename, archive, restore, remove }: {
  history: ResearchSession[]
  active: string | undefined
  busy: boolean
  health: Health
  newResearch: () => void
  open: (session: ResearchSession) => void
  settings: () => void
  rename: (session: ResearchSession) => void
  archive: (session: ResearchSession) => void
  restore: (session: ResearchSession) => void
  remove: (session: ResearchSession) => void
}) {
  const [filter, setFilter] = useState("")
  const [openMenu, setOpenMenu] = useState<string | null>(null)
  const query = filter.trim().toLowerCase()
  const groups = new Map<string, ResearchSession[]>()
  const archivedGroups = new Map<string, ResearchSession[]>()
  useEffect(() => {
    if (!openMenu) return
    const close = (event?: Event) => {
      if (event?.target instanceof Element && event.target.closest(".history-actions")) return
      setOpenMenu(null)
    }
    const escape = (event: globalThis.KeyboardEvent) => { if (event.key === "Escape") close() }
    document.addEventListener("pointerdown", close)
    document.addEventListener("keydown", escape)
    return () => { document.removeEventListener("pointerdown", close); document.removeEventListener("keydown", escape) }
  }, [openMenu])
  for (const session of history) {
    if (!session.taskName.toLowerCase().includes(query) && !questionDetails(session.question).title.toLowerCase().includes(query)) continue
    const date = formatDate(session.createdAt, "day")
    const target = session.archived ? archivedGroups : groups
    const group = target.get(date) ?? []
    group.push(session)
    target.set(date, group)
  }
  const renderSession = (session: ResearchSession) => (
    <li key={session.id} className="history-row">
      <Button className="history-item" onClick={() => open(session)} disabled={busy}
        aria-current={active === session.id ? "page" : undefined} title={session.taskName}>
        {session.archived ? <Archive aria-hidden="true" size={15} /> : <FileText aria-hidden="true" size={15} />} <span>{session.taskName}</span>
      </Button>
      <div className="history-actions" onPointerDown={(event) => event.stopPropagation()}>
        <Button variant="icon" aria-label={`Actions for ${session.taskName}`} aria-expanded={openMenu === session.id} title="Task actions" disabled={busy} onClick={() => setOpenMenu((current) => current === session.id ? null : session.id)}><MoreHorizontal aria-hidden="true" size={17} /></Button>
        {openMenu === session.id ? <div className="history-action-menu" onClick={(event) => event.stopPropagation()}>
          <Button variant="quiet" onClick={() => rename(session)}><Pencil aria-hidden="true" size={14} /> Rename</Button>
          {session.archived ? <Button variant="quiet" onClick={() => restore(session)}><RotateCcw aria-hidden="true" size={14} /> Restore</Button> : <Button variant="quiet" onClick={() => archive(session)}><Archive aria-hidden="true" size={14} /> Archive</Button>}
          <Button variant="quiet" onClick={() => remove(session)}><Trash2 aria-hidden="true" size={14} /> Delete</Button>
        </div> : null}
      </div>
    </li>
  )
  const renderGroup = (date: string, sessions: ResearchSession[], archived = false) => (
    <details className="history-group" key={`${archived ? "archived-" : ""}${date}`} open>
      <summary className="history-group-toggle"><span>{date}</span><ChevronDown aria-hidden="true" size={15} /></summary>
      <ul>{sessions.map(renderSession)}</ul>
    </details>
  )
  return (
    <nav className="sidebar-nav" aria-label="Research workspace navigation">
      <Button className="new-button" onClick={newResearch} disabled={busy}>
        <Plus aria-hidden="true" size={18} /> New research
      </Button>
      <div className="history">
        {history.length ? (
          <>
            <label className="history-search">
              <Search aria-hidden="true" size={15} />
              <input type="search" aria-label="Filter research history" placeholder="Find a session" value={filter}
                onChange={(event) => setFilter(event.target.value)} />
            </label>
            <h2>Research history</h2>
            {groups.size ? Array.from(groups, ([date, sessions]) => renderGroup(date, sessions)) : <p className="history-empty">No active sessions match your search.</p>}
          </>
        ) : <p className="history-empty">Your investigations will appear here as you start them.</p>}
        <div className="archive-section" id="archive-section"><h2>Archives</h2>{archivedGroups.size ? Array.from(archivedGroups, ([date, sessions]) => renderGroup(date, sessions, true)) : <p className="history-empty">Archived investigations will appear here.</p>}</div>
      </div>
      <div className="sidebar-footer">
        <div className={`sidebar-health health--${health}`} role="status"><span aria-hidden="true" />{healthLabels[health]}</div>
        <Button className="settings-button" onClick={settings}>
          <Settings2 aria-hidden="true" size={17} /> Settings
        </Button>
      </div>
    </nav>
  )
}

function CollapsedRail({ busy, health, newResearch, openSearch, openArchives, settings, expand }: {
  busy: boolean
  health: Health
  newResearch: () => void
  openSearch: () => void
  openArchives: () => void
  settings: () => void
  expand: () => void
}) {
  return (
    <div className="collapsed-rail" aria-label="Quick actions">
      <div className="collapsed-brand">
        <img src={`${import.meta.env.BASE_URL}fieldnote-icon.png`} alt="Fieldnote" width={34} height={34} />
        <Button variant="icon" className="collapsed-expand" aria-label="Expand sidebar" onClick={expand}><PanelLeft aria-hidden="true" size={17} /></Button>
      </div>
      <Button variant="icon" aria-label="New research" title="New research" disabled={busy} onClick={newResearch}><Plus aria-hidden="true" size={19} /></Button>
      <Button variant="icon" aria-label="Search research history" title="Search research history" onClick={openSearch}><Search aria-hidden="true" size={19} /></Button>
      <Button variant="icon" aria-label="Open archives" title="Open archives" onClick={openArchives}><Archive aria-hidden="true" size={19} /></Button>
      <div className="collapsed-rail-footer"><span className={`collapsed-health health--${health}`} role="status" aria-label={healthLabels[health]} title={healthLabels[health]}><span aria-hidden="true" /></span><Button variant="icon" aria-label="Settings" title="Settings" onClick={settings}><Settings2 aria-hidden="true" size={19} /></Button></div>
    </div>
  )
}

function App({ signOut }: { signOut?: () => void }) {
  const [workspaceMode, setWorkspaceMode] = useState<"conversation" | "research" | "projects" | "evidence" | "analysis" | "workflows" | "monitors">("conversation")
  const [projectConversationId, setProjectConversationId] = useState<string | null>(null)
  const reduceMotion = useReducedMotion()
  const [theme, setTheme] = useState(currentTheme)
  const [history, setHistory] = useState(readHistory)
  const [sidebar, setSidebar] = useState(true)
  const [sidebarWidth, setSidebarWidth] = useState(() => Math.min(380, Math.max(280, Math.round(window.innerWidth * 0.32))))
  const [dialog, setDialog] = useState<"navigation" | "settings" | "model-settings" | null>(null)
  const [health, setHealth] = useState<Health>("checking")
  const [question, setQuestion] = useState("")
  const [attachments, setAttachments] = useState<AttachmentInput[]>([])
  const [searchLanguage, setSearchLanguage] = useState(readPreferredLanguage)
  const [reportLanguage, setReportLanguage] = useState(readPreferredReportLanguage)
  const [readingLevel, setReadingLevel] = useState<ReadingLevel>("as-written")
  const [optionsOpen, setOptionsOpen] = useState(false)
  const [sending, setSending] = useState(false)
  const [submissionError, setSubmissionError] = useState<string | null>(null)
  const [active, setActive] = useState<ResearchSession | null>(null)
  const [job, setJob] = useState<ResearchJob | null>(null)
  const [statusError, setStatusError] = useState<string | null>(null)
  const [taskDialog, setTaskDialog] = useState<{ kind: "rename" | "archive" | "delete"; session: ResearchSession } | null>(null)
  const [taskNameDraft, setTaskNameDraft] = useState("")
  const [taskActionError, setTaskActionError] = useState("")
  function resizeSidebar(event: PointerEvent<HTMLDivElement>) {
    event.preventDefault()
    event.currentTarget.setPointerCapture(event.pointerId)
    const move = (moveEvent: globalThis.PointerEvent) => {
      const max = Math.min(380, Math.max(280, window.innerWidth * 0.32))
      if (moveEvent.clientX < 280) {
        setSidebar(false)
        return
      }
      setSidebarWidth(Math.round(Math.min(max, Math.max(280, moveEvent.clientX))))
    }
    const stop = () => {
      document.removeEventListener("pointermove", move)
      document.removeEventListener("pointerup", stop)
    }
    document.addEventListener("pointermove", move)
    document.addEventListener("pointerup", stop, { once: true })
  }
  function focusResearchSearch() {
    if (!sidebar) setSidebar(true)
    requestAnimationFrame(() => document.querySelector<HTMLInputElement>(".history-search input")?.focus())
  }
  function openArchivesQuick() {
    if (!sidebar) setSidebar(true)
    requestAnimationFrame(() => document.getElementById("archive-section")?.scrollIntoView({ block: "start" }))
  }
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
        if (next.task_name) {
          setActive((current) => current?.id === next.job_id ? { ...current, taskName: next.task_name! } : current)
          setHistory((items) => items.map((item) => item.id === next.job_id ? { ...item, taskName: next.task_name! } : item))
        }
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
    void listJobs(50, true).then((jobs) => {
      if (!active || !jobs.length) return
      setHistory((items) => {
        const serverSessions = jobs.map((item) => ({
          id: item.job_id,
          question: item.request.question,
          taskName: item.task_name ?? questionDetails(item.request.question).title,
          archived: item.archived,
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
    setWorkspaceMode("research")
    setDialog(null)
    if (activeId === session.id) return
    focusNext.current = true
    setSubmissionError(null)
    setStatusError(null)
    setJob(null)
    setActive(session)
    window.scrollTo(0, 0)
  }

  function openComposer(draft = "", level: ReadingLevel = "as-written") {
    setWorkspaceMode("research")
    setDialog(null)
    setSubmissionError(null)
    setStatusError(null)
    setJob(null)
    setQuestion(draft)
    setReadingLevel(level)
    if (activeId) focusNext.current = true
    else requestAnimationFrame(() => input.current?.focus())
    setActive(null)
    window.scrollTo(0, 0)
  }

  function replaceSession(id: string, taskName: string) {
    setHistory((items) => items.map((item) => item.id === id ? { ...item, taskName } : item))
    setActive((current) => current?.id === id ? { ...current, taskName } : current)
  }

  async function confirmTaskAction() {
    if (!taskDialog) return
    setTaskActionError("")
    try {
      if (taskDialog.kind === "rename") {
        if (taskNameDraft.trim().length < 3) { setTaskActionError("Use at least 3 characters."); return }
        const updated = await renameJob(taskDialog.session.id, taskNameDraft)
        replaceSession(taskDialog.session.id, updated.task_name ?? taskNameDraft.trim())
      } else if (taskDialog.kind === "archive") {
        await archiveJob(taskDialog.session.id)
        setHistory((items) => items.map((item) => item.id === taskDialog.session.id ? { ...item, archived: true } : item))
        if (activeId === taskDialog.session.id) openComposer()
      } else {
        await deleteJob(taskDialog.session.id)
        setHistory((items) => items.filter((item) => item.id !== taskDialog.session.id))
        if (activeId === taskDialog.session.id) openComposer()
      }
      setTaskDialog(null)
    } catch (failure) { setTaskActionError(failure instanceof Error ? failure.message : "The task action failed.") }
  }

  async function restoreTask(session: ResearchSession) {
    setTaskActionError("")
    try {
      await restoreJob(session.id)
      setHistory((items) => items.map((item) => item.id === session.id ? { ...item, archived: false } : item))
      setActive((current) => current?.id === session.id ? { ...current, archived: false } : current)
    } catch (failure) { setTaskActionError(failure instanceof Error ? failure.message : "The task could not be restored.") }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const draft = question.trim()
    if (!draft || sending) return
    const instruction = readingLevels[readingLevel].instruction
    const query = instruction ? `${draft}\n\n${instruction}` : draft
    setSubmissionError(null)
    setSending(true)
    try {
      const response = await createJob(query, searchLanguage, attachments, reportLanguage)
      const session = { id: response.job_id, question: query, taskName: "Researching…", createdAt: new Date().toISOString() }
      setHistory((items) => [session, ...items.filter((item) => item.id !== session.id)].slice(0, 25))
      openSession(session)
      setQuestion("")
      setAttachments([])
    } catch (error) {
      setSubmissionError(error instanceof Error ? error.message : "The question could not be submitted.")
    } finally {
      setSending(false)
    }
  }

  const navigation = {
    history, active: activeId, busy: sending, newResearch: () => openComposer(), open: openSession,
    rename: (session: ResearchSession) => { setTaskNameDraft(session.taskName); setTaskActionError(""); setTaskDialog({ kind: "rename", session }) },
    archive: (session: ResearchSession) => { setTaskActionError(""); setTaskDialog({ kind: "archive", session }) },
    restore: (session: ResearchSession) => { void restoreTask(session) },
    remove: (session: ResearchSession) => { setTaskActionError(""); setTaskDialog({ kind: "delete", session }) },
    settings: () => setDialog("settings"),
  }

  return (
    <MotionConfig reducedMotion="user" transition={{ duration: reduceMotion ? 0 : 0.22, ease: [0.2, 0.65, 0.3, 1] }}>
      <a className="skip-link" href="#workspace">Skip to workspace</a>
      <div className="app-shell">
        <motion.aside className={`desktop-sidebar${sidebar ? "" : " desktop-sidebar--collapsed"}`} aria-label="Research sidebar" id="desktop-sidebar"
          animate={{ width: sidebar ? sidebarWidth : 64, opacity: 1 }} initial={false}>
          <div className="sidebar-inner">
            {sidebar ? <>
              <div className="rail-top">
                <Brand />
                <div className="rail-top-actions">
                  <Button variant="icon" aria-label="Search research history" title="Search research history" onClick={focusResearchSearch}><Search aria-hidden="true" size={18} /></Button>
                  <Button variant="icon" aria-label="Collapse sidebar" aria-controls="desktop-sidebar" aria-expanded={true} onClick={() => setSidebar(false)}><PanelLeft aria-hidden="true" size={17} /></Button>
                </div>
              </div>
              <Sidebar {...navigation} health={health} />
              <div className="sidebar-resize-handle" role="separator" aria-label="Resize sidebar" aria-orientation="vertical"
                aria-valuemin={280} aria-valuemax={380} aria-valuenow={sidebarWidth} tabIndex={0} onPointerDown={resizeSidebar}
                onKeyDown={(event) => {
                  if (event.key === "ArrowLeft") setSidebarWidth((width) => {
                    if (width <= 280) { setSidebar(false); return width }
                    return Math.max(280, width - 16)
                  })
                  if (event.key === "ArrowRight") setSidebarWidth((width) => Math.min(380, width + 16))
                }} />
            </> : <CollapsedRail busy={sending} health={health} newResearch={navigation.newResearch} openSearch={focusResearchSearch}
              openArchives={openArchivesQuick} settings={navigation.settings} expand={() => setSidebar(true)} />}
          </div>
        </motion.aside>
        <div className="workspace-shell">
          <header className="topbar">
            <div className="topbar-context">
              <Button variant="icon" className="mobile-menu" aria-label="Open research navigation"
                aria-haspopup="dialog" onClick={() => setDialog("navigation")}><Menu aria-hidden="true" size={20} /></Button>
              <Button aria-pressed={workspaceMode === "conversation"} onClick={() => { setProjectConversationId(null); setWorkspaceMode("conversation") }}>Conversations</Button>
              <Button aria-pressed={workspaceMode === "projects"} onClick={() => setWorkspaceMode("projects")}>Projects</Button>
              <Button aria-pressed={workspaceMode === "evidence"} onClick={() => setWorkspaceMode("evidence")}>Evidence</Button>
              <Button aria-pressed={workspaceMode === "analysis"} onClick={() => setWorkspaceMode("analysis")}>Analysis</Button>
              <Button aria-pressed={workspaceMode === "workflows"} onClick={() => setWorkspaceMode("workflows")}>Workflows</Button>
              <Button aria-pressed={workspaceMode === "monitors"} onClick={() => setWorkspaceMode("monitors")}>Monitors</Button>
              <Button aria-pressed={workspaceMode === "research"} onClick={() => setWorkspaceMode("research")}>Investigations</Button>
              {signOut ? <Button onClick={signOut}>Sign out</Button> : null}
            </div>
          </header>
          <main ref={main} id="workspace" tabIndex={-1}>
            <AnimatePresence mode="wait" initial={false}>
            {workspaceMode === "conversation" ? (
              <ConversationWorkspace key="conversations" initialConversationId={projectConversationId} openSettings={() => setDialog("model-settings")} />
            ) : workspaceMode === "projects" ? (
              <ProjectWorkspace key="projects" onBack={() => { setProjectConversationId(null); setWorkspaceMode("conversation") }} onOpenConversation={(id) => { setProjectConversationId(id); setWorkspaceMode("conversation") }} />
            ) : workspaceMode === "evidence" ? (
              <Suspense key="evidence" fallback={<div className="workspace-loading" role="status">Loading Evidence workspace…</div>}><EvidenceWorkspace /></Suspense>
            ) : workspaceMode === "analysis" ? (
              <Suspense key="analysis" fallback={<div className="workspace-loading" role="status">Loading Analysis workspace…</div>}><AnalysisWorkspace /></Suspense>
            ) : workspaceMode === "workflows" ? (
              <WorkflowWorkspace key="workflows" />
            ) : workspaceMode === "monitors" ? (
              <MonitorWorkspace key="monitors" />
            ) : active ? (
              <motion.div key={active.id} className="report-view" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }}>
                <Report session={active} job={job?.job_id === active.id ? job : null} error={statusError} refresh={() => {
                  setStatusError(null)
                  setRefreshCount((count) => count + 1)
                }} revise={() => {
                  const { title, level } = questionDetails(active.question)
                  openComposer(title, level)
                }} openSettings={() => setDialog("model-settings")} />
              </motion.div>
            ) : (
              <motion.div key="composer" className="composer-view" initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 8 }}>
                <header className="composer-heading">
                  <h1>What are you looking into?</h1>
                  <p>Start with a question. Follow the evidence wherever it leads.</p>
                </header>
                <div className="home-desk">
                  <form className="composer" ref={form} onSubmit={submit} aria-busy={sending}>
                    <div className="composer-paper">
                      <label htmlFor="research-question">Research question</label>
                      <textarea id="research-question" ref={input} value={question}
                        placeholder="Ask a question or include a public document URL…"
                        onChange={(event) => setQuestion(event.target.value)}
                        onKeyDown={(event) => {
                          if (event.key === "Enter" && (event.ctrlKey || event.metaKey) && !event.nativeEvent.isComposing) {
                            event.preventDefault()
                            form.current?.requestSubmit()
                          }
                        }}
                        required readOnly={sending} rows={4} />
                      <AttachmentBar attachments={attachments} onChange={setAttachments} disabled={sending} />
                    </div>
                    <div className="research-options">
                      <button type="button" className="research-options-trigger" aria-expanded={optionsOpen} aria-controls="research-options-content"
                        onClick={() => setOptionsOpen((open) => !open)}>
                        <SlidersHorizontal aria-hidden="true" size={16} /> Research options <span>{readingLevels[readingLevel].label}</span>
                        <ChevronDown aria-hidden="true" size={15} />
                      </button>
                      <AnimatePresence initial={false}>
                        {optionsOpen ? (
                          <motion.div key="research-options-content" id="research-options-content" className="options-reveal"
                            initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }}>
                            <div className="options-body">
                              <label htmlFor="reading-level">Understanding level</label>
                              <select id="reading-level" value={readingLevel} disabled={sending}
                                onChange={(event) => setReadingLevel(event.target.value as ReadingLevel)}>
                                {Object.entries(readingLevels).map(([value, item]) => <option value={value} key={value}>{item.label}</option>)}
                              </select>
                              <p>{readingLevels[readingLevel].instruction || "Send the question exactly as written."}</p>
                              <label htmlFor="search-language">Search language</label>
                              <select id="search-language" value={searchLanguage} disabled={sending} onChange={(event) => {
                                const next = event.target.value as keyof typeof searchLanguages
                                setSearchLanguage(next)
                                savePreferredLanguage(next)
                              }}>
                                {Object.entries(searchLanguages).map(([value, label]) => <option value={value} key={value}>{label}</option>)}
                              </select>
                              <label htmlFor="report-language">Answer language</label>
                              <select id="report-language" value={reportLanguage} disabled={sending} onChange={(event) => {
                                const next = event.target.value as keyof typeof reportLanguages
                                setReportLanguage(next)
                                savePreferredReportLanguage(next)
                              }}>
                                {Object.entries(reportLanguages).map(([value, label]) => <option value={value} key={value}>{label}</option>)}
                              </select>
                              <Button className="composer-settings" onClick={() => setDialog("model-settings")}><Settings2 aria-hidden="true" size={16} /> Model settings</Button>
                            </div>
                          </motion.div>
                        ) : null}
                      </AnimatePresence>
                    </div>
                    <div className="composer-actions">
                      <span className="keyboard-hint" aria-hidden="true"><kbd>{/Mac|iPhone|iPad/.test(navigator.platform) ? "⌘" : "Ctrl"}</kbd><kbd>↵</kbd></span>
                      <Button variant="primary" type="submit" aria-keyshortcuts="Control+Enter Meta+Enter" disabled={!question.trim() || sending}>
                        {sending ? "Submitting…" : "Start research"} <ArrowRight aria-hidden="true" size={17} />
                      </Button>
                    </div>
                    <div aria-live="polite" className="submission-message">
                      {submissionError ? <p className="submission-error">{submissionError} Your draft is still here. Try submitting again.</p> : null}
                    </div>
                  </form>
                  <section className="examples" aria-labelledby="examples-heading">
                    <h2 id="examples-heading">Starting points</h2>
                    <ul className="example-list">
                      {examples.map(({ label, summary, question: prompt, Icon }) => (
                        <li key={label}>
                          <Button className="example" disabled={sending} onClick={() => {
                            setQuestion(prompt)
                            setSubmissionError(null)
                            input.current?.focus()
                          }}>
                            <span className="example-icon"><Icon aria-hidden="true" size={17} /></span>
                            <span><strong>{label}</strong><span className="example-summary">{summary}</span></span>
                            <ArrowUpRight aria-hidden="true" size={15} />
                          </Button>
                        </li>
                      ))}
                    </ul>
                  </section>
                </div>
                <section className="recent-log" aria-labelledby="recent-heading">
                  <h2 id="recent-heading"><Clock3 aria-hidden="true" size={18} /> Recent investigations</h2>
                  {history.length ? (
                    <ul>{history.slice(0, 4).map((session) => (
                      <li key={session.id}>
                        <Button className="recent-entry" onClick={() => openSession(session)} disabled={sending}>
                          <FileText aria-hidden="true" size={17} />
                          <span>{session.taskName}</span>
                          <time dateTime={session.createdAt}>{formatDate(session.createdAt, "day")}</time>
                          <ArrowRight aria-hidden="true" size={16} />
                        </Button>
                      </li>
                    ))}</ul>
                  ) : <p>Start a research session to build your history here.</p>}
                </section>
              </motion.div>
            )}
            </AnimatePresence>
          </main>
        </div>
      </div>
      {dialog === "navigation" ? (
        <Dialog key="navigation" title="Fieldnote" placement="left" close={() => setDialog(null)}>
          <Sidebar {...navigation} health={health} />
        </Dialog>
      ) : null}
      {dialog === "settings" || dialog === "model-settings" ? (
        <Dialog key="settings" title="Workspace settings" size="wide" className="settings-dialog" close={() => setDialog(null)}>
          <WorkspaceSettings initialTab={dialog === "model-settings" ? "model" : "appearance"}
            theme={theme} changeTheme={changeTheme} />
        </Dialog>
      ) : null}
      {taskDialog ? (
        <Dialog key={taskDialog.kind} title={taskDialog.kind === "rename" ? "Rename task" : taskDialog.kind === "archive" ? "Archive task" : "Delete task"} close={() => setTaskDialog(null)}>
          {taskDialog.kind === "rename" ? (
            <form className="task-dialog-form" onSubmit={(event) => { event.preventDefault(); void confirmTaskAction() }}>
              <label htmlFor="task-name">Task name</label>
              <input id="task-name" autoFocus minLength={3} maxLength={80} value={taskNameDraft} onChange={(event) => setTaskNameDraft(event.target.value)} />
              <p className="settings-hint">This changes the workspace label only; the original research question stays unchanged.</p>
              <div className="dialog-actions"><Button type="submit" variant="primary">Save name</Button><Button type="button" onClick={() => setTaskDialog(null)}>Cancel</Button></div>
            </form>
          ) : (
            <div className="task-dialog-form">
              <p>{taskDialog.kind === "archive" ? `Archive “${taskDialog.session.taskName}”? It will leave active history but remain on the server.` : `Delete “${taskDialog.session.taskName}” permanently? This cannot be undone.`}</p>
              <div className="dialog-actions"><Button variant="primary" onClick={() => void confirmTaskAction()}>{taskDialog.kind === "archive" ? "Archive task" : "Delete task"}</Button><Button onClick={() => setTaskDialog(null)}>Cancel</Button></div>
            </div>
          )}
          {taskActionError ? <p className="model-error" role="alert">{taskActionError}</p> : null}
        </Dialog>
      ) : null}
    </MotionConfig>
  )
}

export default function FieldNote() {
  const [signedIn, setSignedIn] = useState(!isRemoteWorkspace || hasWorkspaceAccess())
  if (!signedIn) return <WorkspaceAccess onOpen={() => setSignedIn(true)} />
  return <App signOut={isRemoteWorkspace ? () => {
    setWorkspaceAccess(null)
    setSignedIn(false)
  } : undefined} />
}
