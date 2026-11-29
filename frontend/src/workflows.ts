export type WorkflowTemplate = { id: string; name: string; description: string; expected_source_types: string[] }
export type WorkflowRun = { id: string; template: WorkflowTemplate; objective: { question: string; scope: string }; status: string; delegated: boolean; delegation_reason?: string | null; policy: { budget_units: number; max_workers: number }; stop_reason?: string | null }
const base = `${import.meta.env.VITE_API_BASE_URL ?? "/api"}/v1/workflows`
export async function workflowTemplates(): Promise<WorkflowTemplate[]> { const r = await fetch(`${base}/templates`); if (!r.ok) throw new Error("Workflow templates could not be loaded."); return r.json() }
export async function createWorkflow(body: object): Promise<WorkflowRun> { const r = await fetch(base, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }); if (!r.ok) throw new Error("Workflow could not be created."); return r.json() }
export async function startWorkflow(id: string): Promise<WorkflowRun> { const r = await fetch(`${base}/${id}/start`, { method: "POST" }); if (!r.ok) throw new Error("Workflow could not be started."); return r.json() }
