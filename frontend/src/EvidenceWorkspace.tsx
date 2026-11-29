import { useEffect, useState } from "react"
import { CheckCircle2, ChevronDown, CircleAlert, FileText } from "lucide-react"
import { graphAudit, graphEdges, listGraphClaims } from "./evidence"
import type { EvidenceEdge, GraphClaim } from "./evidence"

export function EvidenceWorkspace() {
  const [claims, setClaims] = useState<GraphClaim[]>([])
  const [audit, setAudit] = useState<Awaited<ReturnType<typeof graphAudit>> | null>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const [edges, setEdges] = useState<EvidenceEdge[]>([])
  const [error, setError] = useState<string | null>(null)
  useEffect(() => { void Promise.all([listGraphClaims(), graphAudit()]).then(([nextClaims, nextAudit]) => { setClaims(nextClaims); setAudit(nextAudit) }).catch((e) => setError(e instanceof Error ? e.message : "Evidence graph unavailable.")) }, [])
  useEffect(() => { if (selected) void graphEdges(selected).then(setEdges).catch(() => setEdges([])) }, [selected])
  return <section className="evidence-workspace" aria-labelledby="evidence-heading">
    <header className="evidence-heading"><div><p className="eyebrow">Research quality</p><h1 id="evidence-heading">Evidence graph</h1><p>Inspect verified claims, exact passages, source lineage, and unresolved gaps.</p></div></header>
    {error ? <p className="model-error" role="alert">{error}</p> : null}
    <div className="evidence-qa" aria-label="Evidence audit summary">
      <div><CheckCircle2 aria-hidden="true" /><strong>{audit?.valid_citation_count ?? 0}</strong><span>verified citations</span></div>
      <div><CircleAlert aria-hidden="true" /><strong>{audit?.unresolved_gaps.length ?? 0}</strong><span>unresolved gaps</span></div>
      <div><FileText aria-hidden="true" /><strong>{claims.length}</strong><span>claims</span></div>
    </div>
    <div className="evidence-list"><h2>Claims</h2>{claims.length === 0 ? <p className="empty-state">No retained verified claims yet. Complete a research run to populate this view.</p> : claims.map((claim) => <details key={claim.id} open={selected === claim.id} onToggle={(e) => setSelected((e.currentTarget as HTMLDetailsElement).open ? claim.id : null)}><summary><span className={`claim-status claim-status--${claim.status}`}>{claim.status.replaceAll("_", " ")}</span><span>{claim.text}</span><ChevronDown aria-hidden="true" size={16} /></summary>{selected === claim.id ? <div className="claim-detail">{edges.map((edge) => <figure key={edge.id}><blockquote>{edge.excerpt}</blockquote><figcaption><a href={edge.source_url} target="_blank" rel="noreferrer">{edge.source_id}</a>{edge.locator ? ` · ${edge.locator}` : ""}</figcaption></figure>)}</div> : null}</details>)}</div>
  </section>
}
