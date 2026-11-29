export type Analysis = { id: string; kind: string; title: string; status: string; values: Record<string, unknown>; citations: string[]; limitations: string[]; assumptions: string[]; recipe: { input_checksum: string; input_revision_ids: string[] } }
const base = `${import.meta.env.VITE_API_BASE_URL ?? "/api"}/v1/analysis`
export async function createAnalysis(body: object): Promise<Analysis> { const r = await fetch(base, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }); if (!r.ok) throw new Error("Analysis could not be created."); return r.json() }
export async function listAnalyses(): Promise<Analysis[]> { const r = await fetch(base); if (!r.ok) throw new Error("Analysis history could not be loaded."); return r.json() }
