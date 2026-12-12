import { questionDetails } from "./presentation"
import { ApiError, apiJson, isRemoteWorkspace } from "./api"

export type ResearchStatus = "queued" | "running" | "completed" | "failed" | "partial"

export interface AttachmentInput {
  kind: "file" | "image" | "link"
  name: string
  mime_type?: string | null
  size_bytes?: number | null
  content_text?: string | null
  data_base64?: string | null
  url?: string | null
  preview_url?: string | null
}

export interface ResearchSession {
  id: string
  question: string
  taskName: string
  archived?: boolean
  createdAt: string
}

export interface SourceReference {
  url: string
  source_id: string | null
}

export interface Source extends SourceReference {
  title: string
  source_kind?: "web" | "user_attachment"
  extraction_method?: "web_fetch" | "pdf_text" | "plain_text" | "vision_ocr"
  snippet: string | null
  extracted_text: string | null
  content_type: string | null
  retrieved_at: string | null
  canonical_url: string | null
  pages: Array<{ page_number: number; text: string }>
}

interface Finding {
  text: string
  sources: SourceReference[]
  excerpt: string | null
  confidence: number | null
}

export interface ModelResponseDebug {
  provider: string
  model: string
  finish_reason: string
  text: string
}

export interface SearchDebug {
  query: string
  status: string
  result_count: number
  accepted_count: number
  invalid_count: number
  urls: string[]
  error: string | null
}

export interface FetchDebug {
  url: string
  status: string
  extracted_characters: number
  error: string | null
  parent_url?: string | null
  reason?: string | null
}

export interface ResearchDebug {
  searches: SearchDebug[]
  fetches: FetchDebug[]
  budget_exhausted?: boolean
  retry_attempts?: number
}

export interface ResearchTraceEvent {
  timestamp: string
  stage: string
  message: string
  query: string | null
  url: string | null
}

export interface ResearchProgress {
  stage: string
  message: string
  completed_steps: number
  total_steps: number | null
  events: ResearchTraceEvent[]
}

export interface EvidenceAssessment {
  claim: string
  status: "verified" | "corroborated" | "weakly_supported" | "conflicting" | "unknown"
  sources: SourceReference[]
  excerpts: string[]
  direct_support: boolean
  independent_source_count: number
  rationale: string
}

export interface EvidenceReport {
  source_assessments: Array<{
    source: SourceReference
    relevance: string
    provenance: string
    independence_group: string
    notes: string
  }>
  assessments: EvidenceAssessment[]
  unresolved: string[]
}

interface JobCreated {
  job_id: string
  status: ResearchStatus
}

export interface ResearchJob extends JobCreated {
  request: { question: string; language?: string; response_language?: string }
  task_name: string | null
  archived: boolean
  error: string | null
  progress: ResearchProgress
  created_at: string
  updated_at: string
  result: {
    status: ResearchStatus
    task_name: string | null
    answer: string | null
    sources: Source[]
    findings: Finding[]
    error: string | null
    model_response: ModelResponseDebug | null
    research_debug: ResearchDebug | null
    evidence: EvidenceReport | null
    completed_at: string | null
  } | null
}

const statuses = new Set(["queued", "running", "completed", "failed", "partial"])
const historyKey = "fieldnote.research-history.v1"
const placeholderAnswer = "Placeholder result: research execution is not implemented yet."
async function request<T>(path: string, options: RequestInit = {}, timeout = 12_000): Promise<T> {
  try {
    return await apiJson<T>(path, options, timeout)
  } catch (error) {
    if (error instanceof ApiError && error.status === 404 && path.startsWith("/research/")) {
      throw new Error("This job is no longer available in the workspace.")
    }
    if (error instanceof ApiError && error.status === 422) throw new Error("The server could not accept this question.")
    throw error
  }
}

function checkJob(job: JobCreated): void {
  if (typeof job?.job_id !== "string" || !job.job_id || !statuses.has(job.status)) {
    throw new Error("The research API returned an invalid job.")
  }
}

export async function checkHealth(signal: AbortSignal): Promise<boolean> {
  try {
    return (await request<{ status: string }>("/health", { signal }, 4_000)).status === "ok"
  } catch {
    return false
  }
}

export async function createJob(question: string, language = "en", attachments: AttachmentInput[] = [], responseLanguage = "auto"): Promise<JobCreated> {
  const job = await request<JobCreated>("/research", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, language, response_language: responseLanguage,
      ...(attachments.length ? { attachments: attachments.map(({ preview_url: _preview, ...item }) => item) } : {}) }),
  }, 30_000)
  checkJob(job)
  return job
}

export async function readJob(id: string, signal: AbortSignal): Promise<ResearchJob> {
  const job = await request<ResearchJob>(`/research/${encodeURIComponent(id)}`, { signal })
  checkJob(job)
  if (job.job_id !== id || (job.result && (
    !Array.isArray(job.result.sources) || !Array.isArray(job.result.findings)
  ))) {
    throw new Error("The research API returned an invalid job result.")
  }
  return job
}

export async function listJobs(limit = 25, includeArchived = false): Promise<ResearchJob[]> {
  const jobs = await request<ResearchJob[]>(`/research?limit=${encodeURIComponent(String(limit))}&include_archived=${includeArchived}`)
  if (!Array.isArray(jobs)) throw new Error("The research API returned an invalid job list.")
  return jobs.filter((job) => typeof job?.job_id === "string" && statuses.has(job.status))
}

export async function renameJob(id: string, taskName: string): Promise<ResearchJob> {
  return request<ResearchJob>(`/research/${encodeURIComponent(id)}`, {
    method: "PATCH", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ task_name: taskName.trim() }),
  })
}

export async function archiveJob(id: string): Promise<ResearchJob> {
  return request<ResearchJob>(`/research/${encodeURIComponent(id)}/archive`, { method: "POST" })
}

export async function restoreJob(id: string): Promise<ResearchJob> {
  return request<ResearchJob>(`/research/${encodeURIComponent(id)}/restore`, { method: "POST" })
}

export async function deleteJob(id: string): Promise<void> {
  await request<void>(`/research/${encodeURIComponent(id)}`, { method: "DELETE" })
}

export function isPlaceholder(job: ResearchJob): boolean {
  return job.result?.answer === placeholderAnswer
    && job.result.sources.length === 0
    && job.result.findings.length === 0
}

export function readHistory(): ResearchSession[] {
  if (isRemoteWorkspace) return []
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(historyKey) ?? "[]")
    if (!Array.isArray(saved)) return []
    return saved.filter((entry): entry is ResearchSession =>
      typeof entry?.id === "string"
      && typeof entry.question === "string"
      && typeof entry.createdAt === "string"
      && Number.isFinite(Date.parse(entry.createdAt)),
    ).map((entry) => ({ ...entry, taskName: typeof entry.taskName === "string" && entry.taskName.trim() && entry.taskName !== "Previous research" ? entry.taskName : questionDetails(entry.question).title })).slice(0, 25)
  } catch {
    return []
  }
}

export function saveHistory(history: ResearchSession[]): void {
  if (isRemoteWorkspace) return
  try {
    localStorage.setItem(historyKey, JSON.stringify(history))
  } catch {
    // The current tab can still keep its history if browser storage is unavailable.
  }
}

export function webUrl(value: string | null | undefined): string | null {
  if (!value) return null
  try {
    const url = new URL(value)
    return ["https:", "http:"].includes(url.protocol) && !url.username && !url.password ? url.href : null
  } catch {
    return null
  }
}
