export type WorkflowTemplate = { id: string; name: string; description: string; expected_source_types: string[] }
export type WorkflowRun = { id: string; template: WorkflowTemplate; objective: { question: string; scope: string }; status: string; delegated: boolean; delegation_reason?: string | null; policy: { budget_units: number }; budget_used: number; stop_reason?: string | null }
export type WorkflowTask = {
  id: string; name: string; role: string; status: string; research_job_id?: string | null
  objective?: string | null; source_scope: string[]; progress?: string | null; observation?: string | null
  diagnostic?: { code: string; stage: string } | null; recovered: boolean; source_count: number
}
export type WorkflowDetail = {
  run: WorkflowRun; tasks: WorkflowTask[]
  output?: {
    evidence_count: number; limitations: string[]; unresolved_gaps: string[]
    contradictions: { claim: string; rationale: string }[]
    passages: { id: string; excerpt: string; source_url: string; locator?: string | null; worker_role?: string | null }[]
  } | null
}
import { apiJson } from "./api"
const base = "/v1/workflows"
export const workflowTemplates = () => apiJson<WorkflowTemplate[]>(`${base}/templates`)
export const createWorkflow = (body: object) => apiJson<WorkflowRun>(base, { method: "POST", body: JSON.stringify(body) })
export const changeWorkflow = (id: string, action: "start" | "pause" | "resume" | "cancel") =>
  apiJson<WorkflowRun>(`${base}/${id}/${action}`, { method: "POST" })
export const getWorkflow = (id: string, signal?: AbortSignal) =>
  apiJson<WorkflowDetail>(`${base}/${id}`, { signal })
