import { useEffect, useState } from "react"
import type { FormEvent } from "react"
import { ArrowRight, BarChart3, ChevronDown, CircleAlert, Scale } from "lucide-react"
import { createAnalysis, listAnalyses } from "./analysis"
import type { Analysis } from "./analysis"
import { listGraphClaims } from "./evidence"
import type { GraphClaim } from "./evidence"
import { Button, EmptyState } from "./ui"

const kindMeta: Record<string, string> = {
  comparison: "Contrast options side by side across shared criteria.",
  risk: "Surface failure modes, trade-offs, and mitigation evidence.",
  hypothesis: "Test a working proposition against retained claims.",
  scenario: "Evaluate outcomes under explicit boundary assumptions.",
  trend: "Trace how verified evidence shifts across time.",
}

function resultRows(item: Analysis): Array<{ title: string; detail: string }> {
  const rows = item.values.rows ?? item.values.risks ?? item.values.observations ?? item.values.claims
  if (!Array.isArray(rows)) return []
  return rows.flatMap((value, index) => {
    if (typeof value === "string") return [{ title: value, detail: "" }]
    if (!value || typeof value !== "object" || Array.isArray(value)) return []
    const row = value as Record<string, unknown>
    const title = [row.claim, row.description].find((part): part is string => typeof part === "string")
    if (!title) return []
    const metadata = [row.status ?? row.evidence_status, typeof row.confidence === "number" ? `${Math.round(row.confidence * 100)}% confidence` : null, row.recorded_at]
      .filter((part) => typeof part === "string" || typeof part === "number")
      .map(String)
    return [{ title: title || `Evidence ${index + 1}`, detail: metadata.join(" · ") }]
  })
}

export function AnalysisWorkspace() {
  const [items, setItems] = useState<Analysis[]>([])
  const [claims, setClaims] = useState<GraphClaim[]>([])
  const [selectedClaimIds, setSelectedClaimIds] = useState<string[]>([])
  const [claimSearch, setClaimSearch] = useState("")
  const [title, setTitle] = useState("")
  const [kind, setKind] = useState("comparison")
  const [historyLoading, setHistoryLoading] = useState(true)
  const [claimsLoading, setClaimsLoading] = useState(true)
  const [historyError, setHistoryError] = useState<string | null>(null)
  const [claimsError, setClaimsError] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let active = true
    setHistoryLoading(true)
    setClaimsLoading(true)
    setHistoryError(null)
    setClaimsError(null)
    void listAnalyses()
      .then((next) => { if (active) setItems(next) })
      .catch((failure: Error) => { if (active) setHistoryError(failure.message) })
      .finally(() => { if (active) setHistoryLoading(false) })
    void listGraphClaims()
      .then((next) => { if (active) setClaims(next) })
      .catch((failure: Error) => { if (active) setClaimsError(failure.message) })
      .finally(() => { if (active) setClaimsLoading(false) })
    return () => { active = false }
  }, [attempt])

  async function submit(event?: FormEvent<HTMLFormElement>) {
    event?.preventDefault()
    if (!title.trim() || busy) return
    setBusy(true)
    setError(null)
    try {
      const result = await createAnalysis({ kind, title: title.trim(), claim_ids: selectedClaimIds })
      setItems((current) => [result, ...current])
      setTitle("")
      setSelectedClaimIds([])
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Analysis failed.")
    } finally {
      setBusy(false)
    }
  }

  const filteredClaims = claims.filter((claim) => !claimSearch.trim()
    || claim.text.toLowerCase().includes(claimSearch.trim().toLowerCase())
    || claim.provenance.toLowerCase().includes(claimSearch.trim().toLowerCase()))
  const retry = () => setAttempt((value) => value + 1)
  const toggleClaim = (claimId: string) => setSelectedClaimIds((current) => current.includes(claimId)
    ? current.filter((id) => id !== claimId)
    : current.length < 200 ? [...current, claimId] : current)

  return <section className="analysis-workspace" aria-labelledby="analysis-heading">
    <header className="analysis-header"><p className="eyebrow">Knowledge production</p><h1 id="analysis-heading">Turn evidence into analysis</h1><p>Compare retained claims, document limitations, and keep every derived result reproducible.</p></header>
    <div className="analysis-layout">
      <form className="analysis-form" onSubmit={(event) => void submit(event)}>
        <h2>New analysis</h2>
        <label htmlFor="analysis-title">Analysis title</label><input id="analysis-title" value={title} onChange={(event) => setTitle(event.target.value)} placeholder="e.g. SQLite vs PostgreSQL" />
        <label htmlFor="analysis-kind">Analysis type</label><select id="analysis-kind" value={kind} onChange={(event) => setKind(event.target.value)}><option value="comparison">Comparison</option><option value="risk">Risk assessment</option><option value="hypothesis">Hypothesis</option><option value="scenario">Scenario</option><option value="trend">Temporal trend</option></select>
        <p className="analysis-kind-hint">{kindMeta[kind]}</p>
        <fieldset className="analysis-claim-picker" disabled={claimsLoading || busy}>
          <legend>Evidence to include <span>{selectedClaimIds.length} selected</span></legend>
          {claimsLoading ? <div className="model-skeleton" role="status">Loading verified claims…<span aria-hidden="true" /></div>
            : claimsError ? <div className="model-error" role="alert"><p>{claimsError}</p><Button variant="secondary" onClick={retry}>Reload claims</Button></div>
              : claims.length === 0 ? <p className="analysis-kind-hint">No retained claims yet. Complete a research run, then choose its claims here.</p>
                : <><label className="analysis-claim-search" htmlFor="analysis-claim-search">Find claims</label><input id="analysis-claim-search" type="search" value={claimSearch} onChange={(event) => setClaimSearch(event.target.value)} placeholder="Search claim text or provenance" />
                  <div className="analysis-claim-list">{filteredClaims.length ? filteredClaims.map((claim) => <label key={claim.id} className="analysis-claim-option"><input type="checkbox" checked={selectedClaimIds.includes(claim.id)} onChange={() => toggleClaim(claim.id)} /><span><strong>{claim.text}</strong><small>{claim.status.replaceAll("_", " ")} · {Math.round(claim.confidence * 100)}% confidence{claim.provenance ? ` · ${claim.provenance}` : ""}</small></span></label>) : <p className="analysis-kind-hint">No claims match this search.</p>}</div>
                  {selectedClaimIds.length ? <Button variant="quiet" onClick={() => setSelectedClaimIds([])}>Clear selected claims</Button> : null}</>}
        </fieldset>
        <Button variant="primary" type="submit" disabled={!title.trim() || !selectedClaimIds.length || busy || claimsLoading}>{busy ? "Creating…" : "Create analysis"} <ArrowRight aria-hidden="true" size={16} /></Button>
        {error ? <div className="model-error" role="alert"><p>{error}</p></div> : null}
      </form>
      <div className="analysis-history"><h2>Analysis history {items.length ? <span className="analysis-count">{items.length}</span> : null}</h2>
        {historyLoading ? <div className="model-skeleton" role="status">Loading analyses…<span aria-hidden="true" /><span aria-hidden="true" /></div>
          : historyError ? <div className="model-error" role="alert"><p>{historyError}</p><Button variant="secondary" onClick={retry}>Reload analysis history</Button></div>
            : items.length === 0 ? <EmptyState icon={<Scale size={20} />} title="No analyses yet" description="Create an analysis from retained evidence to see its findings and limitations here." />
              : <div className="analysis-cards">{items.map((item) => <article key={item.id} className="analysis-card">
                <div className="analysis-icon">{item.kind === "comparison" ? <Scale aria-hidden="true" size={18} /> : <BarChart3 aria-hidden="true" size={18} />}</div>
                <div className="analysis-card-body"><div className="analysis-card-head"><h3>{item.title}</h3><span className="evidence-status">{item.kind}</span></div>
                  <p>{item.status} · {item.citations.length} claim references</p>{item.limitations.length ? <small><CircleAlert aria-hidden="true" size={14} /> {item.limitations[0]}</small> : null}
                  {resultRows(item).length ? <ul className="analysis-result-list">{resultRows(item).map((row, index) => <li key={`${index}-${row.title}`}><span>{row.title}</span>{row.detail ? <small>{row.detail}</small> : null}</li>)}</ul> : null}
                  {item.assumptions.length || item.limitations.length > 1 || item.citations.length ? <details className="analysis-details"><summary><ChevronDown aria-hidden="true" size={14} /> Assumptions &amp; lineage</summary>
                    {item.assumptions.length ? <ul>{item.assumptions.map((assumption, index) => <li key={`${index}-${assumption}`}>{assumption}</li>)}</ul> : null}
                    {item.limitations.length ? <><strong>Limitations</strong><ul>{item.limitations.map((limitation, index) => <li key={`${index}-${limitation}`}>{limitation}</li>)}</ul></> : null}
                    {item.citations.length ? <p>{item.citations.length} retained claim revision{item.citations.length === 1 ? "" : "s"} pinned as inputs.</p> : null}
                    <p className="analysis-checksum">Input checksum: <code>{item.recipe.input_checksum.slice(0, 16)}</code></p>
                  </details> : null}
                </div>
              </article>)}</div>}
      </div>
    </div>
  </section>
}
