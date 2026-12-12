# API and extensibility specification

## Phase 5 project routes

The local single-user API exposes `/v1/projects` for project CRUD and `/v1/projects/{id}` for instructions, conversation and research-run links, pinned sources, saved findings, notes, memory inspection, selective conversion, and bounded context inspection. These routes reuse the existing SQLite job store and worker; `/research` and `/v1/conversations` remain compatible.

## Current compatibility surface

FastAPI exposes GET /health, POST /research (201), GET /research/{job_id}, GET /research?limit=N and loopback settings routes. The legacy request contains a question. States are queued, running, completed, partial, failed, paused and cancelled. Progress and bounded events are persisted in the local SQLite job repository. A single local coordinator drains queued jobs at API startup while POST retains its background-dispatch compatibility path; revision checks prevent duplicate execution. The frontend uses its /api proxy. Python app.toolkit.research runs synchronously through the same job service. Preserve these clients during migration and update the meaning of evidence statuses in a versioned report or explicit contract change.

### Current search and attachment additions

Research and conversation requests accept a validated search `language` and up to six attachment records: `file`, `image`, or public `link`. Text content is capped at 120,000 characters per file; encoded files at 4 MiB each; aggregate encoded content at 11.2 MB; aggregate text at 240,000 characters; and request JSON at 14 MiB. The server validates payload signatures and rejects credential-bearing links. Job responses include attachment metadata, never inline content or base64. `/settings/model` reads and writes the configured search adapter and bounded research budgets alongside model settings; it reports whether Tavily is configured but never returns provider keys. `auto` routing sends a query to configured Tavily, then configured SearXNG, then DuckDuckGo until results arrive.

## Phase 4 conversation API

The local conversation API is available at `/v1/conversations`. See the
[conversation specification](CONVERSATIONS.md) for routes and behavior.

## Proposed v1 contracts

The local API uses JSON and ISO 8601 timestamps. Version URLs and schema documents. Mutating operations require origin/auth controls and scoped identity. Suggested authenticated shared API is future work. Resource IDs are opaque. Standard failures use a safe code, title, status, request_id and retryability with optional allowlisted field details. Map bad input to 422, conflict to 409, denied to 403 or opaque 404 for resources outside scope, rate limiting to 429, and dependency unavailability to 503. Successful partial research is a job outcome.

| Method and path under /v1 | Behavior |
| --- | --- |
| POST /research | Validate question, typed research and explanation options, scope, budget, locale, artifact preferences and model policy. Return 202 plus job link. Honor an Idempotency-Key scoped to caller and payload. |
| GET /research and /research/{id} | Cursor-paginated summaries and authorized job status, timestamps, usage and actions. Use stable order. |
| GET /research/{id}/events | SSE ordered by committed sequence and Last-Event-ID, with policy-checked replay, keepalives and snapshot recovery on expired cursor. Support polling. |
| POST /research/{id}/control | Validated pause, resume or cancel, optional expected state/version. Return current operation state with conflict when transition no longer valid. |
| POST /research/{id}/continuations | New linked run with updated authorized criteria, inherited permitted evidence and separate limits. |
| GET /research/{id}/result | Immutable report revision summary, conclusions, confidence, stop code, objective coverage, evidence map, limitations and artifact links. |
| GET /research/{id}/sources and /evidence | Cursor pageable. Include public network URLs only when authorized, observed metadata, locators, source availability and evidence IDs. |
| POST /research/{id}/exports | Queue render with pinned revision, format and rights policy. GET /artifacts/{id} returns metadata or an authorized download. |
| /projects and /collections | Save run, pin source version, annotate findings or remove pins. Every action enforces scope and retention. |
| GET /projects/{id}/relationships | In phase 29, query by effective_at and known_at. Return assertion revision, confidence, current access decision and cited evidence IDs. |
| /access/connections and /access/grants | Enumerate sanitized metadata, initiate trusted UI/broker flow and revoke. Secret values never return. |
| /monitors and /briefings | CRUD for opt-in research scope, schedule and pause. Briefing lists and detail reference changes, run and reports. |
| /webhooks | Optional scoped event registration with explicit authorization, safe destination policy and signed redacted notifications with idempotent deliveries. |

GET /research/{id}/sources and GET /research/{id}/evidence are distinct routes. GET /research/{id}/result returns a typed pending problem before report existence and the last committed report snapshot after finalization. Permissions redact trace entries and attachment fields consistently across transport options. Use ETags for stable report revisions. Cap request, page size, concurrency and event backlogs. Prefer central permission checks so list, direct detail and export share policy.

Request options use separate fields. `research_preset` accepts auto or 1–5. `research_overrides` contains optional verification criteria, source requirements and authorized resource caps. `explanation_detail` accepts brief, normal or extended. `audience_level` and `artifact_preferences` control presentation. The resolved research policy is returned separately and remains fixed across presentation-only choices. A deterministic fixture submits depth 4 with brief and extended explanation settings and checks that evidence criteria and budgets match. A depth 1 brief request must resolve a different evidence policy.

In a relationship query, `effective_at` selects the asserted real-world interval. `known_at` selects revisions known at that recorded time. Default each omitted parameter to the query time and echo both values. Querying historical knowledge never revives revoked access. Existing reports and exports use the exact pinned assertion revision.

## Proposed states

| From | Valid next states |
| --- | --- |
| queued | running, cancelled |
| running | pausing, waiting_for_user, completed, partial, failed, cancelling |
| pausing | paused, cancelling, partial, completed, failed |
| waiting_for_user or paused | queued, cancelled |
| cancelling | cancelled |
| completed, partial, failed, cancelled | terminal; continue separately |

Pause and cancel are durable service-level requests in Phase 2. A paused job stops at its next progress checkpoint and can be resumed to queued state; cancellation is terminal and wins over late worker output. Recovered running work is marked failed or partial with an explicit recovery explanation, preserving any committed result. Continuing a terminal job creates a new linked run. A status change and associated event append belong to one transaction.

## Consumers and extensions

### Implemented workspace routes

Conversation memory uses `POST /v1/conversations/{id}/context`, `GET /v1/conversations/{id}/summaries`, `POST /v1/conversations/{id}/summaries/rebuild`, and `PATCH` or `DELETE /v1/conversations/{id}/summary`. Send `use_memory: false` with a conversation message to omit its saved planning references. A summary edit or delete supplies the latest revision. Project memory mutation routes live under `/v1/projects/{id}/memory`.

`GET` and `POST /v1/monitors` list and create monitors. A monitor requires consent. Use `PATCH /v1/monitors/{id}` for pause or alert threshold changes, and `DELETE` to remove it. `GET /v1/monitors/{id}/checks` includes retained occurrences, baselines, changes, and briefing data. `POST /v1/monitors/{id}/checks/{check_id}/read` marks a change read.

Project graph detail, lineage, analysis detail, replay, and artifact routes take `project_id` as a query parameter. An omitted project ID selects global scope. Hosted seats require `Authorization: Bearer …` and `X-Fieldnote-Workspace` on data routes. See the [private deployment guide](../DEPLOYMENT_VERCEL_ORACLE.md).

New research results include an optional `synthesis` record with a mode, run-local packet, selected claim IDs and resolved citations. Each citation carries the retained source ID, title, URL, exact excerpt and optional locator. Older saved results can omit this field. See the [synthesis contract](SYNTHESIS_SPEC.md) for completion and fallback semantics.

Python supports sync convenience and typed asynchronous client, then streaming/cancellation. TypeScript types generated from stable OpenAPI underpin the UI. CLI supports run, inspect, follow and export using scoped credentials or local OS binding. Ship examples for local inference, partial reports and permission denial. The initial plugin interfaces are versioned in-process adapters owned by the installation. Third-party extension execution requires a reviewed isolation and permission model. No adapter may run arbitrary user/model-supplied commands. Webhooks, if authorized later, sign timestamp plus body, cap retries and reject private/unapproved destinations. Contract tests verify old/new API coexistence and client parity.
