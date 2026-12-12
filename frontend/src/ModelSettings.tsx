import { useEffect, useState } from "react"
import type { FormEvent } from "react"
import { CheckCircle2, ChevronDown } from "lucide-react"
import { Button } from "./ui"
import { apiBase, isRemoteWorkspace } from "./api"

type Provider = "ollama" | "openai" | "anthropic" | "google" | "openai-compatible"
interface SavedSettings {
  model_provider: Provider | null
  model_name: string | null
  model_timeout_seconds: number
  cloud_configured: boolean
  local_model_endpoint: string | null
  cloud_model_endpoint: string | null
  search_provider: "duckduckgo" | "tavily" | "searxng" | "auto"
  searxng_url: string | null
  tavily_configured: boolean
  research_timeout_seconds: number
  research_max_searches: number
  research_max_follow_up_searches: number
  research_max_page_fetches: number
  research_retry_attempts: number
  csrf_token: string
}
const url = `${apiBase}/settings/model`
const endpointFor = (provider: Provider | "") => provider === "ollama" ? "http://127.0.0.1:11434" : provider === "openai" ? "https://api.openai.com/v1" : provider === "anthropic" ? "https://api.anthropic.com/v1" : provider === "google" ? "https://generativelanguage.googleapis.com" : ""

async function requestSettings(options: RequestInit): Promise<SavedSettings> {
  const timeout = AbortSignal.timeout(8_000)
  const signal = options.signal ? AbortSignal.any([options.signal, timeout]) : timeout
  const response = await fetch(url, { ...options, cache: "no-store", signal })
  const data = await response.json().catch(() => null)
  if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "The backend could not process model settings.")
  if (typeof data?.csrf_token !== "string" || typeof data?.model_timeout_seconds !== "number") throw new Error("The backend returned invalid model settings.")
  return data as SavedSettings
}

async function fetchModels(settings: SavedSettings, provider: Provider, endpoint: string, apiKey: string): Promise<string[]> {
  const response = await fetch(`${url}/models`, { method: "POST", cache: "no-store", headers: { "Content-Type": "application/json", "X-Model-Settings-Token": settings.csrf_token }, body: JSON.stringify({ model_provider: provider, endpoint: endpoint || null, api_key: apiKey || null }) })
  const data = await response.json().catch(() => null)
  if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "The provider could not return its models.")
  return Array.isArray(data?.models) ? data.models.filter((value: unknown): value is string => typeof value === "string") : []
}

export function ModelSettings() {
  const [settings, setSettings] = useState<SavedSettings | null>(null)
  const [provider, setProvider] = useState<Provider | "">("")
  const [modelName, setModelName] = useState("")
  const [models, setModels] = useState<string[]>([])
  const [endpoint, setEndpoint] = useState("")
  const [apiKey, setApiKey] = useState("")
  const [tavilyKey, setTavilyKey] = useState("")
  const [timeout, setTimeout] = useState("")
  const [saving, setSaving] = useState(false)
  const [fetchingModels, setFetchingModels] = useState(false)
  const [message, setMessage] = useState("")
  const [error, setError] = useState("")
  const [attempt, setAttempt] = useState(0)
  const [searchProvider, setSearchProvider] = useState<SavedSettings["search_provider"]>("duckduckgo")
  const [searxngUrl, setSearxngUrl] = useState("")
  const [researchTimeout, setResearchTimeout] = useState("180")
  const [maxSearches, setMaxSearches] = useState("8")
  const [maxFollowUps, setMaxFollowUps] = useState("4")
  const [maxPageFetches, setMaxPageFetches] = useState("8")
  const [retryAttempts, setRetryAttempts] = useState("1")

  useEffect(() => {
    if (isRemoteWorkspace) return
    const controller = new AbortController()
    requestSettings({ signal: controller.signal }).then((data) => {
      if (controller.signal.aborted) return
      setSettings(data); setProvider(data.model_provider ?? ""); setModelName(data.model_name ?? "")
      setEndpoint(data.model_provider === "ollama" ? (data.local_model_endpoint ?? endpointFor("ollama")) : (data.cloud_model_endpoint ?? endpointFor(data.model_provider ?? "")))
      setTimeout(String(data.model_timeout_seconds))
      setSearchProvider(data.search_provider)
      setSearxngUrl(data.searxng_url ?? "")
      setResearchTimeout(String(data.research_timeout_seconds))
      setMaxSearches(String(data.research_max_searches))
      setMaxFollowUps(String(data.research_max_follow_up_searches))
      setMaxPageFetches(String(data.research_max_page_fetches))
      setRetryAttempts(String(data.research_retry_attempts))
    }).catch((failure) => { if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : "Cannot load model settings.") })
    return () => controller.abort()
  }, [attempt])

  const savedEndpoint = provider === "ollama" ? settings?.local_model_endpoint ?? endpointFor("ollama") : settings?.cloud_model_endpoint ?? ""
  const normalizeUrl = (value: string | null | undefined) => {
    if (!value) return ""
    try { return new URL(value).href.replace(/\/$/, "") } catch { return value.trim() }
  }
  const changed = settings && ((provider || null) !== settings.model_provider || (provider ? modelName.trim() : null) !== settings.model_name || endpoint.trim() !== savedEndpoint || Number(timeout) !== settings.model_timeout_seconds || Boolean(apiKey.trim())
    || searchProvider !== settings.search_provider || normalizeUrl(searxngUrl) !== normalizeUrl(settings.searxng_url)
    || Boolean(tavilyKey.trim()) || Number(researchTimeout) !== settings.research_timeout_seconds || Number(maxSearches) !== settings.research_max_searches
    || Number(maxFollowUps) !== settings.research_max_follow_up_searches || Number(maxPageFetches) !== settings.research_max_page_fetches
    || Number(retryAttempts) !== settings.research_retry_attempts)

  if (isRemoteWorkspace) return <section className="model-settings" aria-labelledby="model-settings-heading">
    <h3 id="model-settings-heading">Research model</h3>
    <p className="settings-hint">This hosted workspace uses the model configured on the Oracle API server. Provider keys stay on that server and are never sent to the browser.</p>
  </section>

  async function discoverModels() {
    if (!settings || !provider || fetchingModels) return
    setFetchingModels(true); setError(""); setMessage("")
    try { const found = await fetchModels(settings, provider, endpoint.trim(), apiKey.trim()); if (!found.length) throw new Error("The provider returned no selectable models."); setModels(found); if (!found.includes(modelName)) setModelName(found[0]); setMessage(`${found.length} model${found.length === 1 ? "" : "s"} found.`) }
    catch (failure) { setError(failure instanceof Error ? failure.message : "Could not fetch models.") }
    finally { setFetchingModels(false) }
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!settings || !changed || saving) return
    if (provider && !modelName.trim()) { setError("Fetch and select a model before saving."); return }
    if (Number(timeout) <= 0) { setError("Enter a timeout greater than zero."); return }
    setSaving(true); setMessage(""); setError("")
    try {
      const data = await requestSettings({ method: "POST", headers: { "Content-Type": "application/json", "X-Model-Settings-Token": settings.csrf_token }, body: JSON.stringify({ model_provider: provider || null, model_name: provider ? modelName.trim() : null, local_model_endpoint: provider === "ollama" ? endpoint.trim() : null, cloud_model_endpoint: provider && provider !== "ollama" ? endpoint.trim() || null : null, cloud_model_api_key: apiKey.trim() || null, ...(tavilyKey.trim() ? { tavily_api_key: tavilyKey.trim() } : {}), model_timeout_seconds: Number(timeout), search_provider: searchProvider, searxng_url: searxngUrl.trim() || null, research_timeout_seconds: Number(researchTimeout), research_max_searches: Number(maxSearches), research_max_follow_up_searches: Number(maxFollowUps), research_max_page_fetches: Number(maxPageFetches), research_retry_attempts: Number(retryAttempts) }) })
      setSettings(data); setProvider(data.model_provider ?? ""); setModelName(data.model_name ?? ""); setApiKey(""); setTavilyKey(""); setEndpoint(data.model_provider === "ollama" ? (data.local_model_endpoint ?? endpointFor("ollama")) : (data.cloud_model_endpoint ?? "")); setTimeout(String(data.model_timeout_seconds)); setMessage("Model settings saved.")
      setSearchProvider(data.search_provider); setSearxngUrl(data.searxng_url ?? "")
      setResearchTimeout(String(data.research_timeout_seconds)); setMaxSearches(String(data.research_max_searches))
      setMaxFollowUps(String(data.research_max_follow_up_searches)); setMaxPageFetches(String(data.research_max_page_fetches))
      setRetryAttempts(String(data.research_retry_attempts))
    } catch (failure) { setError(failure instanceof Error ? failure.message : "Cannot save model settings.") }
    finally { setSaving(false) }
  }

  return <section className="model-settings" aria-labelledby="model-settings-heading">
    <h3 id="model-settings-heading">Research model</h3><p className="settings-hint">Choose a local or cloud model for new research sessions.</p>
    {settings ? <form action={url} method="post" onSubmit={save} aria-labelledby="model-settings-heading"><fieldset className="model-fields" disabled={saving}><legend className="model-legend">Model preferences</legend>
      <label htmlFor="model-provider">Provider</label><div className="model-select"><select id="model-provider" value={provider} onChange={(event) => { const next = event.target.value as Provider | ""; setProvider(next); setModels([]); setModelName(""); setEndpoint(endpointFor(next)); setError(""); setMessage("") }}><option value="">Disabled</option><option value="ollama">Ollama (local)</option><option value="openai">OpenAI</option><option value="anthropic">Anthropic</option><option value="google">Google Gemini</option><option value="openai-compatible">OpenAI-compatible gateway</option></select><ChevronDown aria-hidden="true" size={16} /></div>
      {provider ? <>
        {provider !== "ollama" ? <><label htmlFor="model-api-key">API key</label><input id="model-api-key" type="password" placeholder={settings.cloud_configured ? "Saved key (leave blank to keep)" : "Paste provider API key"} autoComplete="new-password" value={apiKey} onChange={(event) => setApiKey(event.target.value)} /></> : null}
        <label htmlFor="model-endpoint">{provider === "ollama" ? "Ollama endpoint" : "Provider endpoint"}</label><input id="model-endpoint" type="url" required={provider !== "ollama"} value={endpoint} onChange={(event) => { setEndpoint(event.target.value); setModels([]) }} />
        <div className="model-discovery"><Button type="button" variant="secondary" onClick={() => void discoverModels()} disabled={fetchingModels || !endpoint.trim() || (provider !== "ollama" && !apiKey.trim() && !settings.cloud_configured)}>{fetchingModels ? "Fetching models…" : "Fetch available models"}</Button><label htmlFor="model-name">Model</label><div className="model-select"><select id="model-name" required value={modelName} onChange={(event) => setModelName(event.target.value)}><option value="">Choose a fetched model</option>{models.map((model) => <option value={model} key={model}>{model}</option>)}{modelName && !models.includes(modelName) ? <option value={modelName}>{modelName} (saved)</option> : null}</select><ChevronDown aria-hidden="true" size={16} /></div></div>
      </> : null}
      <label htmlFor="model-timeout">Request timeout (seconds)</label><input id="model-timeout" type="number" required min={0} step="any" value={timeout} onChange={(event) => setTimeout(event.target.value)} />
    </fieldset>
    <fieldset className="model-fields" disabled={saving}><legend className="model-legend">Search and research budgets</legend>
      <label htmlFor="search-provider">Search provider</label><div className="model-select"><select id="search-provider" value={searchProvider} onChange={(event) => setSearchProvider(event.target.value as SavedSettings["search_provider"])}>
        <option value="duckduckgo">DuckDuckGo Instant Answers</option><option value="tavily">Tavily</option><option value="searxng">Self-hosted SearXNG</option><option value="auto">Automatic fallback</option>
      </select><ChevronDown aria-hidden="true" size={16} /></div>
      <label htmlFor="tavily-api-key">Tavily API key</label><input id="tavily-api-key" type="password" autoComplete="new-password" placeholder={settings.tavily_configured ? "Saved key (leave blank to keep)" : "Paste Tavily API key"} value={tavilyKey} onChange={(event) => setTavilyKey(event.target.value)} />
      {searchProvider === "tavily" && !settings.tavily_configured && !tavilyKey.trim() ? <p className="model-hint">Tavily needs an API key. You can also configure TAVILY_API_KEY in the backend .env file. Automatic fallback can run without it.</p> : null}
      <label htmlFor="searxng-url">SearXNG base URL</label><input id="searxng-url" type="url" placeholder="http://127.0.0.1:8080" value={searxngUrl} onChange={(event) => setSearxngUrl(event.target.value)} />
      <p className="model-hint">Used by SearXNG and automatic fallback when provided. Do not expose an unauthenticated SearXNG service to the public internet.</p>
      <label htmlFor="research-timeout">Research deadline (seconds)</label><input id="research-timeout" type="number" min={1} max={3600} value={researchTimeout} onChange={(event) => setResearchTimeout(event.target.value)} />
      <label htmlFor="research-searches">Maximum searches</label><input id="research-searches" type="number" min={1} max={32} value={maxSearches} onChange={(event) => setMaxSearches(event.target.value)} />
      <label htmlFor="research-followups">Maximum follow-up searches</label><input id="research-followups" type="number" min={0} max={16} value={maxFollowUps} onChange={(event) => setMaxFollowUps(event.target.value)} />
      <label htmlFor="research-fetches">Maximum pages to retrieve</label><input id="research-fetches" type="number" min={1} max={32} value={maxPageFetches} onChange={(event) => setMaxPageFetches(event.target.value)} />
      <label htmlFor="research-retries">Retry attempts</label><input id="research-retries" type="number" min={0} max={3} value={retryAttempts} onChange={(event) => setRetryAttempts(event.target.value)} />
    </fieldset>
    {provider && provider !== "ollama" ? <p className="model-hint">Provider keys are stored in this machine’s ignored settings file. The file is not encrypted; keep it private. Keys are never returned by the settings API.</p> : null}<p className="model-hint">Tavily credentials use the same local settings file. Leave the field blank to keep the saved key.</p><Button type="submit" variant="primary" disabled={saving || !changed}>{saving ? "Saving…" : "Save settings"}</Button></form> : error ? <Button variant="secondary" onClick={() => { setError(""); setAttempt((value) => value + 1) }}>Try again</Button> : <div className="model-skeleton" role="status">Loading model settings…<span aria-hidden="true" /><span aria-hidden="true" /></div>}
    <div aria-live="polite">{error ? <p className="model-error">{error}</p> : message ? <p className="model-success"><CheckCircle2 aria-hidden="true" size={16} /> {message}</p> : null}</div>
  </section>
}
