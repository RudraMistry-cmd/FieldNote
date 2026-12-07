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
  conversations: { conversation_id: string; project_id: string; provenance: string; attached_at: string; title?: string | null }[]
  research_runs: { job_id: string; project_id: string; origin_conversation_id: string | null; linked_at: string }[]
  sources: { id: string; project_id: string; source_id: string; url: string; title: string; domain: string; excerpt: string | null; metadata: Record<string, unknown>; pinned_at: string }[]
  findings: { id: string; project_id: string; claim: string; status: string; source_ids: string[]; excerpts: string[]; provenance: string; created_at: string; updated_at: string }[]
  notes: { id: string; project_id: string; title: string; text: string; created_at: string; updated_at: string; revision: number }[]
  memory: { id: string; project_id: string; text: string; kind: string; provenance: string; created_at: string; updated_at: string }[]
  conversions: { id: string; project_id: string; conversation_id: string; selected: Record<string, unknown>; created_at: string }[]
}

export async function projectRequest<T>(path = "", options: RequestInit = {}): Promise<T> {
  try {
    return await apiJson<T>(`/v1/projects${path}`, options)
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) throw new Error("This project is no longer available.")
    throw error
  }
}
import { ApiError, apiJson } from "./api"
