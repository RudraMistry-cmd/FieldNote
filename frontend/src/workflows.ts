export type WorkflowTemplate = { id: string; name: string; description: string; expected_source_types: string[] }
export type WorkflowRun = { id: string; template: WorkflowTemplate; objective: { question: string; scope: string }; status: string; delegated: boolean; delegation_reason?: string | null; policy: { budget_units: number; max_workers: number }; stop_reason?: string | null }
export type WorkflowDetail = { run: WorkflowRun; tasks: { id: string; name: string; role: string; status: string; research_job_id?: string | null }[]; output?: { report: string; evidence_count: number; limitations: string[] } | null }
import { apiJson } from "./api"
const base = "/v1/workflows"
export const workflowTemplates = () => apiJson<WorkflowTemplate[]>(`${base}/templates`)
export const createWorkflow = (body: object) => apiJson<WorkflowRun>(base, { method: "POST", body: JSON.stringify(body) })
export const startWorkflow = (id: string) => apiJson<WorkflowRun>(`${base}/${id}/start`, { method: "POST" })
export const getWorkflow = (id: string) => apiJson<WorkflowDetail>(`${base}/${id}`)
