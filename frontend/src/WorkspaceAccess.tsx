import { useState } from "react"
import type { FormEvent } from "react"
import { apiJson, setWorkspaceAccess } from "./api"
import { Button } from "./ui"
import "./conversations.css"

export function WorkspaceAccess({ onOpen }: { onOpen: () => void }) {
  const [workspace, setWorkspace] = useState("")
  const [key, setKey] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")

  async function signIn(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError("")
    const credentials = { workspace: workspace.trim(), key: key.trim() }
    setWorkspaceAccess(credentials, false)
    try {
      const session = await apiJson<{ workspace: string }>("/v1/workspace")
      if (session.workspace !== workspace.trim()) throw new Error("The server returned a different workspace.")
      setWorkspaceAccess(credentials)
      onOpen()
    } catch (failure) {
      setWorkspaceAccess(null)
      setError(failure instanceof Error ? failure.message : "Could not open the workspace.")
    } finally {
      setBusy(false)
    }
  }

  return <main className="workspace-access">
    <h1>Open your FieldNote workspace</h1>
    <form className="conversation-composer" aria-label="Workspace sign-in" onSubmit={(event) => void signIn(event)} aria-busy={busy}>
      <label>Workspace name<input name="workspace" required autoCapitalize="none" spellCheck={false} autoComplete="username"
        pattern="[a-z][a-z0-9\-]{1,31}" value={workspace} disabled={busy} onChange={(event) => setWorkspace(event.target.value)} /></label>
      <label>Access key<input name="access-key" type="password" required maxLength={128} autoComplete="current-password"
        value={key} disabled={busy} onChange={(event) => setKey(event.target.value)} /></label>
      <div aria-live="polite">{error ? <p className="model-error">{error}</p> : null}</div>
      <div><Button variant="primary" type="submit" disabled={busy}>{busy ? "Opening workspace…" : "Open workspace"}</Button></div>
    </form>
  </main>
}
