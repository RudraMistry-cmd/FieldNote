export type GraphClaim = { id: string; text: string; status: string; confidence: number; revision: number; provenance: string; recorded_at: string }
export type EvidenceEdge = { id: string; claim_id: string; source_id: string; source_url: string; excerpt: string; locator?: string | null; dependency_group?: string | null }
import { apiJson } from "./api"
const base = "/v1/graph"
async function get<T>(path: string): Promise<T> { return apiJson<T>(`${base}${path}`) }
export const listGraphClaims = (projectId?: string) => get<GraphClaim[]>(`/claims${projectId ? `?project_id=${projectId}` : ""}`)
export const graphAudit = (projectId?: string) => get<{ citation_count: number; valid_citation_count: number; unsupported_claims: string[]; unresolved_gaps: string[] }>(`/audits${projectId ? `?project_id=${projectId}` : ""}`)
export const graphEdges = (claimId: string) => get<EvidenceEdge[]>(`/claims/${claimId}/evidence`)
