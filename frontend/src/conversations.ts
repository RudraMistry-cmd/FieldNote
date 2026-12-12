export type Conversation = {
  id: string
  title: string
  archived: boolean
  revision: number
}

export type Message = {
  id: string
  role: "user" | "assistant"
  text: string | null
  status: "queued" | "running" | "completed" | "partial" | "failed" | "paused" | "cancelled"
  progress: string | null
  diagnostic?: { code: string; stage: string } | null
  reply_to: string | null
  research_run_id: string | null
  sources: { url: string; source_id: string | null }[]
  reused: boolean
  context_used?: PlanningContext | null
  attachments?: Array<{ kind: "file" | "image" | "link"; name: string; mime_type: string | null; size_bytes: number | null; url: string | null }>
}

export type ConversationDetail = Conversation & { messages: Message[] }
export type ContextItem = { id: string; kind: string; text: string; provenance: string; source_urls: string[];
  recorded_at: string | null; status: string | null; run_id: string | null }
export type PlanningContext = { recent: ContextItem[]; project: ContextItem[]; evidence: ContextItem[]; summary: ContextItem | null }
export type SummaryRevision = { revision: number; items: ContextItem[]; mode: "generated" | "corrected" | "deleted"; created_at: string }

export async function conversationRequest<T>(path = "", options: RequestInit = {}): Promise<T> {
  try {
    return await apiJson<T>(`/v1/conversations${path}`, options)
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) throw new Error("This conversation is no longer available.")
    if (error instanceof ApiError && error.status === 409) {
      throw new Error(path.endsWith("/messages") ? "Restore this conversation before sending a question."
        : "The saved conversation changed. Reload before editing.")
    }
    throw error
  }
}
import { ApiError, apiJson } from "./api"
