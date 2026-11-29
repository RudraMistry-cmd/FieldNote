export const apiBase = (import.meta.env.VITE_RESEARCH_API_URL ?? "").replace(/\/+$/, "") || "/api"

export async function apiJson<T>(path: string, options: RequestInit = {}): Promise<T> {
  const category = path.split(/[/?]/).filter(Boolean).slice(0, 2).join(" ")
  const endpoint = `${category} API`
  const headers = new Headers(options.headers)
  if (options.body && !headers.has("content-type")) headers.set("content-type", "application/json")
  let response: Response
  try {
    response = await fetch(`${apiBase}${path}`, { ...options, cache: "no-store", headers })
  } catch (error) {
    if (options.signal?.aborted) throw error
    throw new Error(`Cannot reach the ${endpoint}. Check that the backend is running and the API origin is configured.`)
  }
  const type = (response.headers.get("content-type") ?? "").split(";")[0].toLowerCase().trim()
  const status = `${endpoint} (HTTP ${response.status})`
  if (type === "text/html") {
    throw new Error(`${status} returned HTML. Check the Vite proxy or VITE_RESEARCH_API_URL.`)
  }
  if (!response.ok) {
    const hint = response.status >= 500 ? " Check that the backend is running and review its terminal." : ""
    throw new Error(`${status} could not complete the request.${hint}`)
  }
  if (response.status === 204) return undefined as T
  if (type !== "application/json" && !type.endsWith("+json")) {
    throw new Error(`${status} returned a non-JSON response. Check the API origin.`)
  }
  try { return await response.json() as T } catch { throw new Error(`${status} returned malformed JSON.`) }
}
