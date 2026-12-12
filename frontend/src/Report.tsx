import { createContext, lazy, Suspense, useContext, useState } from "react"
import type { ComponentProps } from "react"
import {
  ArrowUpRight, BookOpen, CheckCircle2, ChevronDown, ChevronRight, CircleAlert, Clock3,
  Download, ExternalLink, FileText, Printer, RotateCw, Settings2, SquarePen,
} from "lucide-react"
import { motion } from "motion/react"
import type { Components } from "react-markdown"
import { isPlaceholder, webUrl } from "./research"
import type { EvidenceReport, ResearchJob, ResearchSession, Source, SourceReference } from "./research"
import { formatDate, questionDetails, readingLevels } from "./presentation"
import { ResearchActivity, ResearchPlan, stageLabel } from "./ResearchActivity"
import { Button, Dialog } from "./ui"

const Markdown = lazy(() => import("./ReportMarkdown"))

interface SourceCitation {
  source: Source
  index: number
}

type SourceSelection = { source: Source; page?: number; originalUrl?: string }

const CitationContext = createContext<{
  sourceAt: Map<string, SourceCitation>
  openSource: (selection: SourceSelection) => void
} | null>(null)

function documentUrl(href: string) {
  const url = new URL(href)
  url.hash = ""
  return url.href
}

function ReportLink({ href, children }: ComponentProps<"a">) {
  const citations = useContext(CitationContext)
  const url = webUrl(href)
  const citation = url ? citations?.sourceAt.get(documentUrl(url)) : undefined
  const page = url ? Number(new URL(url).hash.match(/^#page=(\d+)$/)?.[1]) || undefined : undefined
  return citation && citations && url ? (
    <button type="button" className="inline-citation" onClick={() => citations.openSource({ source: citation.source, page, originalUrl: url })}>
      {children}
    </button>
  ) : <span>{children}</span>
}

const reportComponents: Components = {
  h1: ({ children }) => <h3>{children}</h3>,
  h2: ({ children }) => <h3>{children}</h3>,
  img: () => null,
  a: ReportLink,
}

function domain(value: string) {
  const url = webUrl(value)
  return url ? new URL(url).hostname : "Source"
}

function phase(job: ResearchJob | null, error: string | null) {
  if (error) return { label: "Status unavailable", detail: error, kind: "warning", Icon: CircleAlert }
  if (!job) return { label: "Loading job", detail: "Checking the server for the latest status.", kind: "loading", Icon: Clock3 }
  if (isPlaceholder(job)) return {
    label: "Research execution unavailable",
    detail: "The server accepted this question. Its current runner returns a placeholder, so no answer or evidence was collected.",
    kind: "warning",
    Icon: CircleAlert,
  }
  const issue = job.error || job.result?.error
  switch (job.status) {
    case "queued":
      return { label: "Queued", detail: "The server has queued this job.", kind: "waiting", Icon: Clock3 }
    case "running":
      return {
        label: job.progress?.stage ? stageLabel(job.progress.stage) : "Research in progress",
        detail: job.progress?.message || "Checking for updates from the research server.",
        kind: "loading", Icon: Clock3,
      }
    case "failed":
      return { label: "Research failed", detail: issue || "The server reported a failure.", kind: "error", Icon: CircleAlert }
    case "partial":
      return { label: "Partial result", detail: issue || "The server returned an incomplete report. Review the available findings and sources below.", kind: "warning", Icon: CircleAlert }
    case "completed":
      return {
        label: "Completed",
        detail: !job.result
          ? "The server marked this job complete without a report."
          : job.result.completed_at ? formatDate(job.result.completed_at) : null,
        kind: "success",
        Icon: CheckCircle2,
      }
  }
}

const evidenceLabels = {
  verified: "Verified",
  corroborated: "Corroborated",
  weakly_supported: "Weakly supported",
  conflicting: "Conflicting",
  unknown: "Unresolved",
} as const

function refersTo(reference: SourceReference, source: Source) {
  const referenceUrl = webUrl(reference.url)
  const sourceUrl = webUrl(source.url)
  return (reference.source_id != null && reference.source_id === source.source_id)
    || (referenceUrl !== null && sourceUrl !== null && documentUrl(referenceUrl) === documentUrl(sourceUrl))
}

function SourceDialog({ selection, evidence, close }: {
  selection: SourceSelection; evidence?: EvidenceReport | null; close: () => void
}) {
  const { source, page, originalUrl } = selection
  const url = webUrl(originalUrl ?? source.url)
  const canonical = webUrl(source.canonical_url)
  const assessment = evidence?.source_assessments.find((item) => refersTo(item.source, source))
  const related = evidence?.assessments.filter((item) => item.sources.some((reference) => refersTo(reference, source))) ?? []
  const citedPage = source.pages.find((item) => item.page_number === page)
  return (
    <Dialog title="Source details" placement="right" close={close}>
      <div className="source-detail">
        <div className="source-identity"><FileText aria-hidden="true" size={17} /> {source.source_kind === "user_attachment"
          ? `User attachment${source.content_type === "application/pdf" ? " · PDF" : ""}`
          : source.content_type === "application/pdf" ? "PDF document" : "Web source"}</div>
        <h3>{source.title}</h3>
        <dl className="source-meta">
          <div><dt>Origin</dt><dd>{source.source_kind === "user_attachment" ? "Provided in this research request" : domain(source.url)}</dd></div>
          {source.retrieved_at ? <div><dt>Retrieved</dt><dd>{formatDate(source.retrieved_at)}</dd></div> : null}
          {source.pages.length ? <div><dt>Pages retained</dt><dd>{source.pages.length}</dd></div> : null}
          {assessment ? <div><dt>Relevance</dt><dd>{assessment.relevance}</dd></div> : null}
          {canonical && canonical !== webUrl(source.url) ? (
            <div><dt>Canonical URL</dt><dd><a href={canonical} target="_blank" rel="noreferrer">{canonical}</a></dd></div>
          ) : null}
        </dl>
        {url && source.source_kind !== "user_attachment" ? (
          <a className="button button--secondary source-original" href={url} target="_blank" rel="noreferrer">
            Open original source {page ? `· Page ${page}` : ""}<ExternalLink aria-hidden="true" size={14} />
          </a>
        ) : null}
        {source.extraction_method === "vision_ocr" ? <p className="source-snippet">This passage was transcribed from your image by the selected model. Check it against the original image before relying on the transcription.</p> : null}
        {source.snippet ? <p className="source-snippet">{source.snippet}</p> : null}
        {citedPage ? (
          <section className="source-text"><h4>Cited page {citedPage.page_number}</h4><p>{citedPage.text}</p></section>
        ) : null}
        {related.length ? (
          <section className="source-text">
            <h4>Associated evidence</h4>
            <ul className="source-claims">{related.map((claim, index) => (
              <li key={index}><span className={`evidence-status evidence-status--${claim.status}`}>{evidenceLabels[claim.status]}</span>{claim.claim}</li>
            ))}</ul>
          </section>
        ) : null}
        <div className="source-text">
          <h4>Extracted content</h4>
          {source.pages.length ? (
            source.pages.map((item) => (
              <details className="report-disclosure" key={item.page_number}>
                <summary><ChevronDown aria-hidden="true" size={16} /> Page {item.page_number}</summary>
                <p>{item.text}</p>
              </details>
            ))
          ) : <p>{source.extracted_text || "The server has not supplied extracted text for this source."}</p>}
        </div>
      </div>
    </Dialog>
  )
}

export function Report({ session, job, error, refresh, revise, openSettings }: {
  session: ResearchSession
  job: ResearchJob | null
  error: string | null
  refresh: () => void
  revise: () => void
  openSettings: () => void
}) {
  const [selected, setSelected] = useState<SourceSelection | null>(null)
  const status = phase(job, error)
  const result = job && !isPlaceholder(job) ? job.result : null
  const sources = result?.sources ?? []
  const sourceAt = new Map(sources.flatMap((source, index) => {
    const url = webUrl(source.url)
    return url ? [[documentUrl(url), { source, index }] as const] : []
  }))
  const { Icon } = status
  const { title: originalQuestion, level } = questionDetails(session.question)
  const title = job?.task_name ?? session.taskName
  const running = job?.status === "running" || job?.status === "queued"
  const hasActivity = Boolean(job?.progress && (running || job.progress.events.length))
  const hasEvidence = Boolean(result?.findings.length || result?.evidence)

  return (
    <div className="report">
      <header className="report-heading">
        <div className="report-meta">
          <span className="report-date"><Clock3 aria-hidden="true" size={15} /> <time dateTime={session.createdAt}>{formatDate(session.createdAt)}</time></span>
          {level !== "as-written" ? <span className="report-level">{readingLevels[level].label} explanation</span> : null}
          {job?.status === "completed" ? <span className="status-tag status-tag--success" role="status">Completed</span> : null}
          {result?.answer ? <div className="report-export-actions">
            <Button variant="quiet" onClick={() => {
              const lines = [`# ${title}`, "", `Question: ${originalQuestion}`, `Date: ${formatDate(session.createdAt)}`, "", result.answer || "",
                ...(sources.length ? ["", "## Sources", "", ...sources.map((item, index) => item.source_kind === "user_attachment"
                  ? `${index + 1}. ${item.title} (user-provided attachment; retained with the research run)`
                  : `${index + 1}. [${item.title || item.url}](${item.url})`)] : [])]
              const blob = new Blob([lines.join("\n")], { type: "text/markdown;charset=utf-8" })
              const href = URL.createObjectURL(blob)
              const anchor = document.createElement("a")
              anchor.href = href
              anchor.download = `${title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "fieldnote-report"}.md`
              anchor.click()
              window.setTimeout(() => URL.revokeObjectURL(href), 1000)
            }}><Download aria-hidden="true" size={15} /> Export Markdown</Button>
            <Button variant="quiet" onClick={() => window.print()}><Printer aria-hidden="true" size={15} /> Print / PDF</Button>
          </div> : null}
        </div>
        <h1>{title}</h1>
        {title !== originalQuestion ? <p className="report-question">{originalQuestion}</p> : null}
        {result && (result.answer || hasEvidence || sources.length || hasActivity) ? (
          <nav className="report-index" aria-label="Investigation sections">
            {result.answer ? <a href="#answer-heading">Report</a> : null}
            {hasEvidence ? <a href={result.evidence ? "#evidence-heading" : "#findings-heading"}>Evidence</a> : null}
            {sources.length ? <a href="#report-sources">Sources <span>{sources.length}</span></a> : null}
            {hasActivity ? <a href="#report-activity">Activity</a> : null}
          </nav>
        ) : null}
      </header>
      {job?.status !== "completed" || !result ? <div className="status-region" role="status" aria-atomic="true">
          <motion.div key={status.label} className={`status-card status-card--${status.kind}`}
            initial={{ y: 3 }} animate={{ y: 0 }}>
            <span className="status-icon">
              <Icon aria-hidden="true" size={19} />
            </span>
            <div><strong>{status.label}</strong>{status.detail ? <p>{status.detail}</p> : null}</div>
          </motion.div>
      </div> : null}
      {error || job?.status === "failed" || job?.status === "partial" ? (
        <div className="report-recovery">
          {error ? <Button variant="secondary" onClick={refresh}><RotateCw aria-hidden="true" size={16} /> Check again</Button> : null}
          <Button variant="secondary" onClick={revise}><SquarePen aria-hidden="true" size={16} /> Revise question</Button>
          {job?.status === "failed" ? <Button onClick={openSettings}><Settings2 aria-hidden="true" size={16} /> Model settings</Button> : null}
        </div>
      ) : null}
      {running && job?.progress ? <ResearchActivity progress={job.progress} live /> : null}
      {result ? (
        <div className={`report-grid ${sources.length ? "report-grid--with-sources" : ""}`}>
          <div className="report-body">
            {result.answer ? (
              <article className="report-section answer-section" aria-labelledby="answer-heading">
                <h2 id="answer-heading" tabIndex={-1}>Research report</h2>
                <div className="markdown">
                  <CitationContext value={{ sourceAt, openSource: setSelected }}>
                    <Suspense fallback={<p>Loading report…</p>}>
                      <Markdown skipHtml components={reportComponents}>{result.answer}</Markdown>
                    </Suspense>
                  </CitationContext>
                </div>
              </article>
            ) : null}
            {result.findings.length ? (
              <section className="report-section" aria-labelledby="findings-heading">
                <h2 id="findings-heading" tabIndex={-1}>Findings and evidence</h2>
                <div className="findings">
                  {result.findings.map((finding, index) => (
                    <article className="finding" key={index}>
                      <p>{finding.text}</p>
                      {finding.excerpt ? (
                        <details>
                          <summary><ChevronRight aria-hidden="true" size={15} /> View evidence</summary>
                          <blockquote>{finding.excerpt}</blockquote>
                        </details>
                      ) : null}
                      <div className="citations">
                        {finding.sources.map((reference, referenceIndex) => {
                          const url = webUrl(reference.url)
                          const citation = url ? sourceAt.get(documentUrl(url)) : undefined
                          if (citation) return (
                            <Button className="citation" key={referenceIndex} onClick={() => setSelected({ source: citation.source })}>
                              <span>{citation.index + 1}</span> {domain(reference.url)}
                            </Button>
                          )
                          return url ? (
                            <a className="citation" key={referenceIndex} href={url} target="_blank" rel="noreferrer">
                              {domain(url)} <ArrowUpRight aria-hidden="true" size={13} />
                            </a>
                          ) : null
                        })}
                      </div>
                    </article>
                  ))}
                </div>
              </section>
            ) : null}
            {!result.answer ? (
              <section className="empty-report" aria-label="Answer availability">
                <BookOpen aria-hidden="true" size={24} />
                <div><h2>No answer was produced</h2>
                  <p>{sources.length || result.evidence?.assessments.length
                    ? "You can still review the sources and evidence this run collected."
                    : "This run did not return an answer or source material."}</p></div>
              </section>
            ) : null}
            {result.evidence ? (
              <section className="report-section evidence-report" aria-labelledby="evidence-heading">
                <h2 id="evidence-heading" tabIndex={-1}>Evidence evaluation</h2>
                {result.evidence.assessments.length ? (
                  <ul className="evidence-list">
                    {result.evidence.assessments.map((assessment, index) => (
                      <li key={`${assessment.claim}-${index}`}>
                        <strong className={`evidence-status evidence-status--${assessment.status}`}>{evidenceLabels[assessment.status]}</strong>
                        <p>{assessment.claim}</p>
                        <small>{assessment.rationale}</small>
                        {assessment.excerpts.length || assessment.sources.length ? (
                          <details className="report-disclosure evidence-disclosure">
                            <summary><ChevronDown aria-hidden="true" size={16} /> Supporting material</summary>
                            {assessment.excerpts.map((excerpt, excerptIndex) => <blockquote key={excerptIndex}>{excerpt}</blockquote>)}
                            <div className="citations">{assessment.sources.map((reference, referenceIndex) => {
                              const url = webUrl(reference.url)
                              const citation = url ? sourceAt.get(documentUrl(url)) : undefined
                              return citation ? (
                                <Button className="citation" key={referenceIndex} onClick={() => setSelected({ source: citation.source })}>
                                  <span>{citation.index + 1}</span> {domain(reference.url)}
                                </Button>
                              ) : null
                            })}</div>
                          </details>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                ) : <p className="no-result">No directly supported claims were verified yet.</p>}
                {result.evidence.unresolved.length ? (
                  <p className="evidence-unresolved"><strong>Unresolved:</strong> {result.evidence.unresolved.join(" ")}</p>
                ) : null}
              </section>
            ) : null}
            {hasActivity && job?.progress ? <ResearchActivity progress={job.progress} live={false} /> : null}
            {result.model_response && job?.progress.events.some((event) => event.stage === "planning") ? (
              <ResearchPlan raw={result.model_response.text} />
            ) : null}
            {result.model_response ? (
              <section className="report-section model-debug" aria-labelledby="model-response-heading">
                <h2 id="model-response-heading">Model response</h2>
                <details open={job?.status === "failed"}>
                  <summary>Show raw completion</summary>
                  <dl className="model-debug-meta">
                    <div><dt>Provider</dt><dd>{result.model_response.provider}</dd></div>
                    <div><dt>Model</dt><dd>{result.model_response.model}</dd></div>
                    <div><dt>Finish reason</dt><dd>{result.model_response.finish_reason}</dd></div>
                  </dl>
                  <pre className="model-debug-output" role="region" aria-label="Raw model completion" tabIndex={0}><code>{result.model_response.text}</code></pre>
                </details>
              </section>
            ) : null}
            {result.research_debug ? (
              <section className="report-section model-debug" aria-labelledby="research-debug-heading">
                <h2 id="research-debug-heading">Research trace</h2>
                <details open={job?.status === "failed"}>
                  <summary>Show search and retrieval diagnostics</summary>
                  <div className="research-debug-list">
                    {result.research_debug.budget_exhausted ? <p className="debug-error">The research budget was exhausted.</p> : null}
                    {result.research_debug.retry_attempts ? <p>Search retries: {result.research_debug.retry_attempts}</p> : null}
                    <h3>Search requests</h3>
                    {result.research_debug.searches.length ? (
                      <ul>
                        {result.research_debug.searches.map((search, index) => (
                          <li key={`${search.query}-${index}`}>
                            <strong>{search.status}</strong> <code>{search.query}</code>
                            <span>{search.accepted_count}/{search.result_count} results accepted</span>
                            {search.invalid_count ? <span>{search.invalid_count} invalid result(s)</span> : null}
                            {search.error ? <span className="debug-error">{search.error}</span> : null}
                          </li>
                        ))}
                      </ul>
                    ) : <p>No search requests were recorded.</p>}
                    <h3>Page retrievals</h3>
                    {result.research_debug.fetches.length ? (
                      <ul>
                        {result.research_debug.fetches.map((fetch, index) => (
                          <li key={`${fetch.url}-${index}`}>
                            <strong>{fetch.status}</strong> <code>{fetch.url}</code>
                            {fetch.parent_url ? <span>Followed from <code>{fetch.parent_url}</code>{fetch.reason ? ` — ${fetch.reason}` : ""}</span> : null}
                            {fetch.extracted_characters ? <span>{fetch.extracted_characters.toLocaleString()} text characters extracted</span> : null}
                            {fetch.error ? <span className="debug-error">{fetch.error}</span> : null}
                          </li>
                        ))}
                      </ul>
                    ) : <p>No page retrievals were attempted.</p>}
                  </div>
                </details>
              </section>
            ) : null}
          </div>
          {sources.length ? (
            <aside className="sources" id="report-sources" aria-labelledby="sources-heading" tabIndex={-1}>
              <h2 id="sources-heading"><BookOpen aria-hidden="true" size={17} /> Sources <span>{sources.length}</span></h2>
              <ol>
                {sources.map((source, index) => (
                  <li key={`${source.url}-${index}`}>
                    <Button className="source-row" onClick={() => setSelected({ source })}>
                      <span className="source-number" aria-hidden="true">{index + 1}</span>
                      <span><strong>{source.title}</strong><small>{domain(source.url)}{source.content_type === "application/pdf" ? " · PDF" : ""}</small></span>
                      <ChevronRight aria-hidden="true" size={16} />
                    </Button>
                  </li>
                ))}
              </ol>
            </aside>
          ) : null}
        </div>
      ) : null}
      {selected ? <SourceDialog selection={selected} evidence={result?.evidence} close={() => setSelected(null)} /> : null}
    </div>
  )
}
