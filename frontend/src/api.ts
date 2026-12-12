const configured = (import.meta.env.VITE_RESEARCH_API_URL ?? "").trim().replace(/\/+$/, "")
export const isRemoteWorkspace = Boolean(configured)
export const apiBase = configured || "/api"
const ACCESS_STORAGE_KEY = "fieldnote.remote-workspace-access.v1"

function readStoredAccess(): { workspace: string; key: string } | null {
  if (!isRemoteWorkspace) return null
  try {
    const raw = window.sessionStorage.getItem(ACCESS_STORAGE_KEY)
    if (!raw) return null
    const value: unknown = JSON.parse(raw)
    if (value && typeof value === "object"
      && "workspace" in value && typeof value.workspace === "string" && value.workspace.trim()
      && "key" in value && typeof value.key === "string" && value.key.trim()) {
      return { workspace: value.workspace, key: value.key }
    }
  } catch {
    // Storage is optional and may be disabled by browser policy.
  }
  return null
}

let access: { workspace: string; key: string } | null = readStoredAccess()

export function hasWorkspaceAccess(): boolean {
  return Boolean(access)
}

export function setWorkspaceAccess(credentials: typeof access, persist = true) {
  access = credentials
  if (!persist) return
  try {
    if (credentials && isRemoteWorkspace) {
      window.sessionStorage.setItem(ACCESS_STORAGE_KEY, JSON.stringify(credentials))
    } else {
      window.sessionStorage.removeItem(ACCESS_STORAGE_KEY)
    }
  } catch {
    // Storage is optional and may be disabled by browser policy.
  }
}

export class ApiError extends Error {
  constructor(message: string, readonly status: number) { super(message) }
}

export async function apiJson<T>(path: string, options: RequestInit = {}, timeoutMs = 12_000): Promise<T> {
  const category = path.split(/[/?]/).filter(Boolean).slice(0, 2).join(" ")
  const endpoint = `${category} API`
  const headers = new Headers(options.headers)
  if (options.body && !headers.has("content-type")) headers.set("content-type", "application/json")
  if (isRemoteWorkspace) {
    const url = new URL(apiBase)
    if (url.protocol !== "https:" || url.origin !== apiBase) {
      throw new Error("Set VITE_RESEARCH_API_URL to the hosted API HTTPS origin.")
    }
    if (access) {
      headers.set("Authorization", `Bearer ${access.key}`)
      headers.set("X-Fieldnote-Workspace", access.workspace)
    }
  }
  const timeout = AbortSignal.timeout(timeoutMs)
  const signal = options.signal ? AbortSignal.any([options.signal, timeout]) : timeout
  let response: Response
  try {
    response = await fetch(`${apiBase}${path}`, {
      ...options, signal, cache: "no-store", headers, redirect: isRemoteWorkspace ? "error" : "follow",
    })
  } catch (error) {
    if (options.signal?.aborted) throw error
    if (timeout.aborted) throw new Error(`The ${endpoint} request timed out.`)
    throw new Error(`Cannot reach the ${endpoint}. Check that the backend is running and the API origin is configured.`)
  }
  const type = (response.headers.get("content-type") ?? "").split(";")[0].toLowerCase().trim()
  const status = `${endpoint} (HTTP ${response.status})`
  if (type === "text/html") {
    throw new Error(`${status} returned HTML. Check the Vite proxy or VITE_RESEARCH_API_URL.`)
  }
  if (!response.ok) {
    if (response.status === 401) throw new ApiError("The workspace name or access key was not accepted.", 401)
    if (response.status === 429) throw new ApiError("The workspace limit was reached. Try again shortly.", 429)
    if (response.status === 413) throw new ApiError("The workspace request was too large.", 413)
    const hint = response.status >= 500 ? " Check that the backend is running and review its terminal." : ""
    throw new ApiError(`${status} could not complete the request.${hint}`, response.status)
  }
  if (response.status === 204) return undefined as T
  if (type !== "application/json" && !type.endsWith("+json")) {
    throw new Error(`${status} returned a non-JSON response. Check the API origin.`)
  }
  try { return await response.json() as T } catch { throw new Error(`${status} returned malformed JSON.`) }
}
