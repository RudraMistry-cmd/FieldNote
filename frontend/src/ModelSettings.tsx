import { useEffect, useState } from "react"
import type { FormEvent } from "react"
import { CheckCircle2, ChevronDown } from "lucide-react"
import { Button } from "./ui"

type Provider = "ollama" | "openai-compatible"

interface SavedSettings {
  model_provider: Provider | null
  model_name: string | null
  model_timeout_seconds: number
  cloud_configured: boolean
  csrf_token: string
}

const url = "/api/settings/model"

async function requestSettings(options: RequestInit): Promise<SavedSettings> {
  const timeout = AbortSignal.timeout(8_000)
  const signal = options.signal ? AbortSignal.any([options.signal, timeout]) : timeout
  const response = await fetch(url, { ...options, cache: "no-store", signal })
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    throw new Error(typeof data?.detail === "string" ? data.detail : "The backend could not process model settings.")
  }
  if (typeof data?.csrf_token !== "string" || typeof data?.model_timeout_seconds !== "number") {
    throw new Error("The backend returned invalid model settings.")
  }
  return data as SavedSettings
}

export function ModelSettings() {
  const [settings, setSettings] = useState<SavedSettings | null>(null)
  const [provider, setProvider] = useState<Provider | "">("")
  const [modelName, setModelName] = useState("")
  const [timeout, setTimeout] = useState("")
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState("")
  const [error, setError] = useState("")
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    requestSettings({ signal: controller.signal }).then((data) => {
      if (controller.signal.aborted) return
      setSettings(data)
      setProvider(data.model_provider ?? "")
      setModelName(data.model_name ?? "")
      setTimeout(String(data.model_timeout_seconds))
    }).catch((failure) => {
      if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : "Cannot load model settings.")
    })
    return () => controller.abort()
  }, [attempt])

  const changed = settings && (
    (provider || null) !== settings.model_provider
    || (provider ? modelName.trim() : null) !== settings.model_name
    || Number(timeout) !== settings.model_timeout_seconds
  )

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!settings || !changed || saving) return
    const timeoutInput = event.currentTarget.elements.namedItem("model-timeout") as HTMLInputElement
    const modelInput = event.currentTarget.elements.namedItem("model-name") as HTMLInputElement | null
    if (modelInput && !modelName.trim()) {
      modelInput.setCustomValidity("Enter a model name.")
      modelInput.reportValidity()
      return
    }
    if (Number(timeout) <= 0) {
      timeoutInput.setCustomValidity("Enter a timeout greater than zero.")
      timeoutInput.reportValidity()
      return
    }
    setSaving(true)
    setMessage("")
    setError("")
    try {
      const data = await requestSettings({
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Model-Settings-Token": settings.csrf_token },
        body: JSON.stringify({
          model_provider: provider || null,
          model_name: provider ? modelName.trim() : null,
          model_timeout_seconds: Number(timeout),
        }),
      })
      setSettings(data)
      setProvider(data.model_provider ?? "")
      setTimeout(String(data.model_timeout_seconds))
      setModelName(data.model_name ?? "")
      setMessage("Model settings saved.")
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Cannot save model settings.")
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="model-settings" aria-labelledby="model-settings-heading">
      <h3 id="model-settings-heading">Research model</h3>
      <p className="settings-hint">Choose the model for new research sessions.</p>
      {settings ? (
        <form action={url} method="post" onSubmit={save} aria-labelledby="model-settings-heading">
          <fieldset className="model-fields" disabled={saving}>
            <legend className="model-legend">Model preferences</legend>
            <label htmlFor="model-provider">Provider</label>
            <div className="model-select">
              <select id="model-provider" name="model-provider" value={provider} onChange={(event) => {
                setProvider(event.target.value as Provider | "")
                setError("")
                setMessage("")
              }}>
                <option value="">Disabled</option>
                <option value="ollama">Ollama (local)</option>
                <option value="openai-compatible">OpenAI-compatible (cloud)</option>
              </select>
              <ChevronDown aria-hidden="true" size={16} />
            </div>
            {provider ? (
              <>
                <label htmlFor="model-name">Model name</label>
                <input id="model-name" name="model-name" required maxLength={200} autoComplete="off"
                  autoCapitalize="none" spellCheck={false} value={modelName} onChange={(event) => {
                    event.target.setCustomValidity("")
                    setModelName(event.target.value)
                    setMessage("")
                  }} />
              </>
            ) : null}
            <label htmlFor="model-timeout">Request timeout (seconds)</label>
            <input id="model-timeout" name="model-timeout" required type="number" min={0} step="any"
              value={timeout} onChange={(event) => {
                event.target.setCustomValidity("")
                setTimeout(event.target.value)
                setMessage("")
              }} />
          </fieldset>
          {provider === "openai-compatible" ? (
            <p className="model-hint">
              {settings.cloud_configured ? "Cloud endpoint and key are configured." : "Set the cloud endpoint and key in the backend .env file."}
            </p>
          ) : null}
          <Button type="submit" variant="primary" disabled={saving || !changed}>{saving ? "Saving…" : "Save model settings"}</Button>
        </form>
      ) : error ? (
        <Button variant="secondary" onClick={() => { setError(""); setAttempt((value) => value + 1) }}>Try again</Button>
      ) : <div className="model-skeleton" role="status">Loading model settings…<span aria-hidden="true" /><span aria-hidden="true" /></div>}
      <div aria-live="polite">
        {error ? <p className="model-error">{error}</p> : message ? <p className="model-success"><CheckCircle2 aria-hidden="true" size={16} /> {message}</p> : null}
      </div>
    </section>
  )
}
