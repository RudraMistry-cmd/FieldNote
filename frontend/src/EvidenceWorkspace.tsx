import { useDeferredValue, useEffect, useState } from "react"
import { CheckCircle2, ChevronDown, CircleAlert, FileText, Search, ShieldCheck } from "lucide-react"
import { graphAudit, graphEdges, listGraphClaims } from "./evidence"
import type { EvidenceEdge, GraphClaim } from "./evidence"
import { Button, EmptyState } from "./ui"

const statusFilters = ["all", "verified", "corroborated", "weakly_supported", "conflicting", "unknown"] as const
type StatusFilter = typeof statusFilters[number]
const filterLabels: Record<StatusFilter, string> = {
  all: "All claims", verified: "Verified", corroborated: "Corroborated",
  weakly_supported: "Weakly supported", conflicting: "Conflicting", unknown: "Unresolved",
}

export function EvidenceWorkspace() {
  const [claims, setClaims] = useState<GraphClaim[]>([])
  const [audit, setAudit] = useState<Awaited<ReturnType<typeof graphAudit>> | null>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const [edges, setEdges] = useState<EvidenceEdge[]>([])
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all")
  const [query, setQuery] = useState("")
  const deferredQuery = useDeferredValue(query)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let active = true
    setLoading(true)
    setError(null)
    void Promise.all([listGraphClaims(), graphAudit()])
      .then(([nextClaims, nextAudit]) => {
        if (!active) return
        setClaims(nextClaims)
        setAudit(nextAudit)
      })
      .catch((failure) => {
        if (active) setError(failure instanceof Error ? failure.message : "Evidence graph unavailable.")
      })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [attempt])

  useEffect(() => {
    let active = true
    setEdges([])
    if (selected) void graphEdges(selected).then((next) => { if (active) setEdges(next) }).catch(() => { if (active) setEdges([]) })
    return () => { active = false }
  }, [selected])

  const search = deferredQuery.trim().toLowerCase()
  const filteredClaims = claims.filter((claim) => {
    if (statusFilter !== "all" && claim.status !== statusFilter) return false
    return !search || claim.text.toLowerCase().includes(search) || claim.provenance.toLowerCase().includes(search)
  })

  return <section className="evidence-workspace" aria-labelledby="evidence-heading">
    <header className="evidence-heading"><div><p className="eyebrow">Research quality</p><h1 id="evidence-heading">Evidence graph</h1><p>Inspect verified claims, exact passages, source lineage, and unresolved gaps.</p></div></header>
    {error ? <div className="model-error" role="alert"><p>{error}</p><Button variant="secondary" onClick={() => setAttempt((value) => value + 1)}>Retry evidence graph</Button></div> : null}
    <div className="evidence-qa" aria-label="Evidence audit summary">
      <div><CheckCircle2 aria-hidden="true" /><strong>{audit?.valid_citation_count ?? 0}</strong><span>verified citations</span></div>
      <div><CircleAlert aria-hidden="true" /><strong>{audit?.unresolved_gaps.length ?? 0}</strong><span>unresolved gaps</span></div>
      <div><FileText aria-hidden="true" /><strong>{claims.length}</strong><span>claims retained</span></div>
    </div>
    <div className="evidence-toolbar">
      <label className="evidence-search"><Search aria-hidden="true" size={16} /><span className="sr-only">Filter claims</span><input type="search" placeholder="Filter claims or provenance…" value={query} onChange={(event) => setQuery(event.target.value)} /></label>
      <div className="evidence-filters" role="group" aria-label="Filter by verification status">
        {statusFilters.map((filter) => <button key={filter} type="button" className="button button--quiet evidence-filter-pill" aria-pressed={statusFilter === filter} onClick={() => setStatusFilter(filter)}>{filterLabels[filter]}</button>)}
      </div>
    </div>
    <div className="evidence-list"><h2>Claims {filteredClaims.length !== claims.length ? `(${filteredClaims.length} of ${claims.length})` : ""}</h2>
      {loading ? <div className="model-skeleton" role="status">Loading evidence graph…<span aria-hidden="true" /><span aria-hidden="true" /></div>
        : error ? null
          : claims.length === 0 ? <EmptyState icon={<ShieldCheck size={20} />} title="No retained verified claims yet" description="Complete a research run to populate this view." />
            : filteredClaims.length === 0 ? <EmptyState icon={<Search size={20} />} title="No claims match your filter" description="Try another verification status or clear the search filter." action={<Button variant="secondary" onClick={() => { setQuery(""); setStatusFilter("all") }}>Clear filters</Button>} />
              : filteredClaims.map((claim) => <details key={claim.id} open={selected === claim.id} onToggle={(event) => setSelected((event.currentTarget as HTMLDetailsElement).open ? claim.id : null)}>
                <summary><span className={`claim-status claim-status--${claim.status}`}>{claim.status.replaceAll("_", " ")}</span><span className="claim-text">{claim.text}</span><ChevronDown aria-hidden="true" size={16} /></summary>
                {selected === claim.id ? <div className="claim-detail"><p className="claim-meta"><span>Confidence {Math.round(claim.confidence * 100)}%</span>{claim.provenance ? <span> · {claim.provenance}</span> : null}</p>
                  {edges.length ? edges.map((edge) => <figure key={edge.id}><blockquote>{edge.excerpt}</blockquote><figcaption><a href={edge.source_url} target="_blank" rel="noreferrer">{edge.source_id}</a>{edge.locator ? ` · ${edge.locator}` : ""}</figcaption></figure>) : <p className="project-empty">No linked passages recorded for this claim.</p>}
                </div> : null}
              </details>)}
    </div>
  </section>
}
