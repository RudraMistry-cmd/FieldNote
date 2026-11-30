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
}

export type ConversationDetail = Conversation & { messages: Message[] }
export type ContextItem = { id: string; kind: string; text: string; provenance: string; source_urls: string[];
  recorded_at: string | null; status: string | null; run_id: string | null }
export type PlanningContext = { recent: ContextItem[]; project: ContextItem[]; evidence: ContextItem[]; summary: ContextItem | null }
export type SummaryRevision = { revision: number; items: ContextItem[]; mode: "generated" | "corrected" | "deleted"; created_at: string }

const base = (import.meta.env.VITE_RESEARCH_API_URL ?? "").replace(/\/+$/, "") || "/api"

export async function conversationRequest<T>(path = "", options: RequestInit = {}): Promise<T> {
  const timeout = AbortSignal.timeout(12_000)
  const signal = options.signal ? AbortSignal.any([options.signal, timeout]) : timeout
  let response: Response
  try {
    response = await fetch(`${base}/v1/conversations${path}`, {
      ...options, signal, cache: "no-store",
      headers: options.body ? { "Content-Type": "application/json" } : undefined,
    })
  } catch {
    throw new Error(timeout.aborted ? "The conversation request timed out." : "Cannot reach the conversation API.")
  }
  if (response.status === 404) throw new Error("This conversation is no longer available.")
  if (response.status === 409) throw new Error("Restore this conversation before sending a question.")
  if (!response.ok) throw new Error(`The conversation API returned HTTP ${response.status}.`)
  return response.status === 204 ? undefined as T : await response.json() as T
}
