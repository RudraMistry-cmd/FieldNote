export type Analysis = { id: string; kind: string; title: string; status: string; values: Record<string, unknown>; citations: string[]; limitations: string[]; assumptions: string[]; recipe: { input_checksum: string; input_revision_ids: string[] } }
import { apiJson } from "./api"
const base = "/v1/analysis"
export const createAnalysis = (body: object) => apiJson<Analysis>(base, { method: "POST", body: JSON.stringify(body) })
export const listAnalyses = () => apiJson<Analysis[]>(base)
