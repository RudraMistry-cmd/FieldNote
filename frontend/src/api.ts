export const apiBase = (import.meta.env.VITE_RESEARCH_API_URL ?? "").replace(/\/+$/, "") || "/api"

export async function apiJson<T>(path: string, options: RequestInit = {}): Promise<T> {
  let response: Response
  try { response = await fetch(`${apiBase}${path}`, { ...options, cache: "no-store", headers: options.body ? { "Content-Type": "application/json", ...options.headers } : options.headers }) }
  catch { throw new Error("Cannot reach the research API. Check that the backend is running and the API origin is configured.") }
  const type = response.headers.get("content-type") ?? ""
  if (!response.ok) {
    if (type.includes("text/html")) throw new Error(`Research API routing failed (HTTP ${response.status}). The backend endpoint was not reached.`)
    let detail = ""
    try { detail = (await response.json()).detail ?? "" } catch { /* non-JSON error */ }
    throw new Error(detail || `Research API returned HTTP ${response.status}.`)
  }
  if (!type.includes("application/json")) throw new Error("Research API returned HTML instead of JSON. Check the Vite proxy or VITE_RESEARCH_API_URL.")
  try { return await response.json() as T } catch { throw new Error("Research API returned malformed JSON.") }
}
