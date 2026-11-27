import { createContext, lazy, Suspense, useContext, useState } from "react"
import type { ComponentProps } from "react"
import {
  ArrowUpRight, BookOpen, CheckCircle2, ChevronRight, CircleAlert, Clock3,
  ExternalLink, FileText, RotateCw,
} from "lucide-react"
import { AnimatePresence, motion } from "motion/react"
import type { Components } from "react-markdown"
import { isPlaceholder, webUrl } from "./research"
import type { ResearchJob, ResearchSession, Source } from "./research"
import { Button, Dialog } from "./ui"

const dateTime = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" })
const Markdown = lazy(() => import("react-markdown"))

interface SourceCitation {
  source: Source
  index: number
}

const CitationContext = createContext<{
  sourceAt: Map<string, SourceCitation>
  openSource: (source: Source) => void
} | null>(null)

function ReportLink({ href, children }: ComponentProps<"a">) {
  const citations = useContext(CitationContext)
  const url = webUrl(href)
  const citation = url ? citations?.sourceAt.get(url) : undefined
  return citation && citations ? (
    <button type="button" className="inline-citation" onClick={() => citations.openSource(citation.source)}>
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

function formatDate(value: string) {
  const date = new Date(value)
  return Number.isFinite(date.getTime()) ? dateTime.format(date) : null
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
        label: job.progress?.stage ? `Research: ${job.progress.stage.replaceAll("_", " ")}` : "Research in progress",
        detail: job.progress?.message || "Checking for updates from the research server.",
        kind: "loading", Icon: Clock3,
      }
    case "failed":
      return { label: "Research failed", detail: issue || "The server reported a failure.", kind: "warning", Icon: CircleAlert }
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

function SourceDialog({ source, close }: { source: Source; close: () => void }) {
  const url = webUrl(source.url)
  const canonical = webUrl(source.canonical_url)
  return (
    <Dialog title="Source details" placement="right" close={close}>
      <div className="source-detail">
        <div className="source-mark"><FileText aria-hidden="true" size={20} /></div>
        <h3>{source.title}</h3>
        <dl className="source-meta">
          <div><dt>Website</dt><dd>{domain(source.url)}</dd></div>
          {source.content_type ? <div><dt>Content type</dt><dd>{source.content_type}</dd></div> : null}
          {source.pages.length ? <div><dt>Pages extracted</dt><dd>{source.pages.length}</dd></div> : null}
          {source.retrieved_at ? <div><dt>Retrieved</dt><dd>{formatDate(source.retrieved_at)}</dd></div> : null}
          {canonical && canonical !== url ? (
            <div><dt>Canonical URL</dt><dd><a href={canonical} target="_blank" rel="noreferrer">{canonical}</a></dd></div>
          ) : null}
        </dl>
        {url ? (
          <a className="button button--secondary" href={url} target="_blank" rel="noreferrer">
            Open original source <ExternalLink aria-hidden="true" size={14} />
          </a>
        ) : null}
        {source.snippet ? <p className="source-snippet">{source.snippet}</p> : null}
        <div className="source-text">
          <h4>Extracted content</h4>
          <p>{source.extracted_text || "The server has not supplied extracted text for this source."}</p>
        </div>
      </div>
    </Dialog>
  )
}

export function Report({ session, job, error, refresh }: {
  session: ResearchSession
  job: ResearchJob | null
  error: string | null
  refresh: () => void
}) {
  const [selected, setSelected] = useState<Source | null>(null)
  const status = phase(job, error)
  const result = job && !isPlaceholder(job) ? job.result : null
  const sources = result?.sources ?? []
  const sourceAt = new Map(sources.flatMap((source, index) => {
    const url = webUrl(source.url)
    return url ? [[url, { source, index }] as const] : []
  }))
  const { Icon } = status

  return (
    <div className="report">
      <header className="report-heading">
        <div className="report-meta">
          <div className="report-date"><Clock3 aria-hidden="true" size={14} /> {formatDate(session.createdAt)}</div>
          {sources.length ? (
            <a className="sources-jump" href="#report-sources">
              <BookOpen aria-hidden="true" size={15} /> Sources ({sources.length})
            </a>
          ) : null}
        </div>
        <h1>{session.question}</h1>
      </header>
      <div className="status-region" role="status" aria-atomic="true">
        <AnimatePresence initial={false} mode="wait">
          <motion.div key={status.label} className={`status-card status-card--${status.kind}`}
            initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -4 }}>
            <span className="status-icon">
              <Icon aria-hidden="true" size={19} />
            </span>
            <div><strong>{status.label}</strong>{status.detail ? <p>{status.detail}</p> : null}</div>
          </motion.div>
        </AnimatePresence>
      </div>
      {error ? (
        <Button variant="secondary" onClick={refresh} className="refresh-button">
          <RotateCw aria-hidden="true" size={15} /> Check again
        </Button>
      ) : null}
      {job?.status === "running" && job.progress?.events.length ? (
        <section className="report-section live-trace" aria-labelledby="live-trace-heading">
          <div className="live-trace-heading"><h2 id="live-trace-heading">Live research trace</h2><span>{job.progress.completed_steps} step{job.progress.completed_steps === 1 ? "" : "s"}</span></div>
          <ol aria-live="polite">
            {job.progress.events.slice(-8).map((event, index) => (
              <li key={`${event.timestamp}-${index}`}>
                <span className="trace-stage">{event.stage.replaceAll("_", " ")}</span>
                <span>{event.message}</span>
              </li>
            ))}
          </ol>
        </section>
      ) : null}
      {result ? (
        <div className={`report-grid ${sources.length ? "report-grid--with-sources" : ""}`}>
          <div className="report-body">
            {result.answer ? (
              <article className="report-section answer-section" aria-labelledby="answer-heading">
                <h2 id="answer-heading">Research report</h2>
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
                <h2 id="findings-heading">Findings and evidence</h2>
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
                          const citation = url ? sourceAt.get(url) : undefined
                          if (citation) return (
                            <Button className="citation" key={referenceIndex} onClick={() => setSelected(citation.source)}>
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
            {!result.answer && !result.findings.length && !sources.length ? <p className="no-result">No report or evidence is available yet.</p> : null}
            {result.evidence ? (
              <section className="report-section evidence-report" aria-labelledby="evidence-heading">
                <h2 id="evidence-heading">Evidence evaluation</h2>
                {result.evidence.assessments.length ? (
                  <ul className="evidence-list">
                    {result.evidence.assessments.map((assessment, index) => (
                      <li key={`${assessment.claim}-${index}`}>
                        <strong className={`evidence-status evidence-status--${assessment.status}`}>{assessment.status.replaceAll("_", " ")}</strong>
                        <p>{assessment.claim}</p>
                        <small>{assessment.rationale}</small>
                      </li>
                    ))}
                  </ul>
                ) : <p className="no-result">No directly supported claims were verified yet.</p>}
                {result.evidence.unresolved.length ? (
                  <p className="evidence-unresolved"><strong>Unresolved:</strong> {result.evidence.unresolved.join(" ")}</p>
                ) : null}
              </section>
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
                    <Button className="source-row" onClick={() => setSelected(source)}>
                      <span className="source-number" aria-hidden="true">{index + 1}</span>
                      <span><strong>{source.title}</strong><small>{domain(source.url)}</small></span>
                      <ChevronRight aria-hidden="true" size={16} />
                    </Button>
                  </li>
                ))}
              </ol>
            </aside>
          ) : null}
        </div>
      ) : null}
      {selected ? <SourceDialog source={selected} close={() => setSelected(null)} /> : null}
    </div>
  )
}
