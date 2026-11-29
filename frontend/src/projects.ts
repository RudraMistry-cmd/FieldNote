export type Project = {
  id: string
  title: string
  description: string
  instructions: string
  archived: boolean
  deleted: boolean
  revision: number
  created_at: string
  updated_at: string
  conversation_count: number
  research_run_count: number
  source_count: number
  finding_count: number
  note_count: number
  memory_count: number
}

export type ProjectDetail = Project & {
  conversations: { conversation_id: string; project_id: string; provenance: string; attached_at: string }[]
  research_runs: { job_id: string; project_id: string; origin_conversation_id: string | null; linked_at: string }[]
  sources: { id: string; project_id: string; source_id: string; url: string; title: string; domain: string; excerpt: string | null; metadata: Record<string, unknown>; pinned_at: string }[]
  findings: { id: string; project_id: string; claim: string; status: string; source_ids: string[]; excerpts: string[]; provenance: string; created_at: string; updated_at: string }[]
  notes: { id: string; project_id: string; title: string; text: string; created_at: string; updated_at: string; revision: number }[]
  memory: { id: string; project_id: string; text: string; kind: string; provenance: string; created_at: string; updated_at: string }[]
  conversions: { id: string; project_id: string; conversation_id: string; selected: Record<string, unknown>; created_at: string }[]
}

const base = (import.meta.env.VITE_RESEARCH_API_URL ?? "").replace(/\/+$/, "") || "/api"

export async function projectRequest<T>(path = "", options: RequestInit = {}): Promise<T> {
  const timeout = AbortSignal.timeout(12_000)
  const signal = options.signal ? AbortSignal.any([options.signal, timeout]) : timeout
  let response: Response
  try {
    response = await fetch(`${base}/v1/projects${path}`, { ...options, signal, cache: "no-store", headers: options.body ? { "Content-Type": "application/json" } : undefined })
  } catch {
    throw new Error(timeout.aborted ? "The project request timed out." : "Cannot reach the project API.")
  }
  if (response.status === 404) throw new Error("This project is no longer available.")
  if (!response.ok) throw new Error(`The project API returned HTTP ${response.status}.`)
  return response.status === 204 ? undefined as T : await response.json() as T
}
