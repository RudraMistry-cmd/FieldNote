import { ChevronDown, Clock3 } from "lucide-react"
import { motion } from "motion/react"
import { formatDate } from "./presentation"
import type { ResearchProgress, ResearchTraceEvent } from "./research"

const stageLabels: Record<string, string> = {
  queued: "Queue", planning: "Planning", searching: "Search", retrieving: "Retrieval",
  follow_up: "Follow-up", evaluating: "Evidence review", synthesizing: "Synthesis",
  completed: "Completed", partial: "Partial result", failed: "Failed",
}

export function stageLabel(stage: string) {
  return stageLabels[stage] ?? stage.replaceAll("_", " ")
}

function EventList({ events, live = false }: { events: ResearchTraceEvent[]; live?: boolean }) {
  return (
    <ol className="activity-events">
      {events.map((event) => (
        <motion.li key={`${event.timestamp}-${event.stage}-${event.message}`}
          initial={live ? { opacity: 0, y: 4 } : false} animate={{ opacity: 1, y: 0 }}>
          <span className="event-dot" aria-hidden="true" />
          <div>
            <span className="event-stage">{stageLabel(event.stage)}</span>
            <p>{event.message}</p>
          </div>
          <time dateTime={event.timestamp}>{formatDate(event.timestamp, "time")}</time>
        </motion.li>
      ))}
    </ol>
  )
}

export function ResearchActivity({ progress, live }: { progress: ResearchProgress; live: boolean }) {
  const events = progress.events
  const newest = events.slice(-7).reverse()
  const earlier = events.slice(0, -7).reverse()
  return (
    <section className="activity" id="report-activity" aria-labelledby="activity-heading" tabIndex={-1}>
      <div className="activity-title">
        <h2 id="activity-heading">{live ? "Live research trace" : "Investigation activity"}</h2>
        <span><Clock3 aria-hidden="true" size={15} /> {progress.completed_steps} {progress.completed_steps === 1 ? "recorded step" : "recorded steps"}</span>
      </div>
      {newest.length ? (
        <>
          <EventList events={newest} live={live} />
          {earlier.length ? (
            <details className="report-disclosure">
              <summary><ChevronDown aria-hidden="true" size={16} /> Earlier activity ({earlier.length})</summary>
              <EventList events={earlier} />
            </details>
          ) : null}
        </>
      ) : <p className="activity-empty">Activity will appear here as the backend records it.</p>}
    </section>
  )
}

export function ResearchPlan({ raw }: { raw: string }) {
  let tasks: unknown
  try {
    tasks = JSON.parse(raw.trim().replace(/^```(?:json)?\s*|\s*```$/gi, ""))?.tasks
  } catch {
    return null
  }
  if (!Array.isArray(tasks) || !tasks.length || tasks.length > 6) return null
  const valid = tasks.every((task) => typeof task?.question === "string" && Array.isArray(task.queries)
    && task.queries.length <= 3 && task.queries.every((query: unknown) => typeof query === "string"))
  if (!valid) return null
  const plan = tasks as { question: string; queries: string[] }[]
  return (
    <details className="report-disclosure plan">
      <summary><ChevronDown aria-hidden="true" size={16} /> Research plan ({plan.length} {plan.length === 1 ? "task" : "tasks"})</summary>
      <ol>{plan.map(({ question, queries }, index) => (
        <li key={index}><strong>{question}</strong>{queries.length ? <ul>{queries.map((query, queryIndex) => <li key={queryIndex}>{query}</li>)}</ul> : null}</li>
      ))}</ol>
    </details>
  )
}
