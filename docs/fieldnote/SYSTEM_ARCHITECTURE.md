# System architecture

Phase 5 is a bounded project layer over the existing conversation service and research worker. Project context is assembled from instructions, notes, saved findings, pinned excerpts, and bounded conversation text, marked as untrusted reference data, and passed through the existing planning/evidence/synthesis pipeline. It is not a second research engine or evidence graph.

Preserve the existing FastAPI/Pydantic and React/TypeScript/Vite boundaries. Start with a local host, an API process, a small worker pool, a SQLite repository and local asset storage when persistence is authorized. Use a distinct process for untrusted browser and document processing. Use loopback APIs and restricted interprocess channels with independent policies. Later shared deployment is a distinct trust boundary and storage migration.

```mermaid
flowchart LR
  UI[React workspace] --> API[FastAPI API]
  CLI[SDK and CLI] --> API
  API --> USE[Research application service]
  USE --> STORE[(Jobs, versions, evidence, events)]
  USE --> WORK[Leased coordinator]
  WORK --> PLAN[Intent and planning]
  WORK --> ACCESS[Policy and access router]
  ACCESS --> SEARCH[Search adapters]
  ACCESS --> HTTP[Public HTTP]
  ACCESS --> BROWSER[Isolated browser worker]
  BROWSER --> VAULT[Scoped account broker]
  HTTP --> PARSE[Restricted parser]
  BROWSER --> PARSE
  PARSE --> CORPUS[Corpus and locators]
  CORPUS --> STORE
  STORE --> QA[Evidence and coverage]
  QA --> WORK
  QA --> REPORT[Verified report model]
  REPORT --> EXPORT[Format renderers]
  REPORT --> STORE
  WORK --> MODELS[Local and opted-in model adapters]
  CLOCK[Opt-in scheduler] --> USE
  STORE --> INTEL[Projects, graph, change and analysis views]
  INTEL --> API
```

## Module boundaries

| Boundary | Existing owner → proposed change |
| --- | --- |
| Clients and contracts | frontend/src, backend/app/api and toolkit. Keep one application service. Add thin versioned API and clients, typed progress and access errors. |
| Run state | services/research_jobs.py → persistent repository, queue, effect ledger and event stream. Store method transitions and revisions transactionally. |
| Research policy | planning.py, execution.py, adaptive.py → coordinator with validated task DAG, depth policy, scope ledger and baseline deterministic fallback. |
| Retrieval | search/, web/, corpus.py → discovery adapters, HTTP router, browser IPC, parser registry and historical representation store. |
| Model interface | llm/ → provider capability negotiation, structured decoding and per-purpose route constrained by data policy. |
| Evidence and artifact | evidence.py, synthesis.py, models/ → evidence graph, report validation and independent export workers. |
| Expansion | Future packages workspace/, audit/, scholarly/, investigations/, analytics/, knowledge/, monitors/. All use the same typed evidence, policy and events. |

## Conversational entry point

The conversation service commits a message pair and queued research job in the
same local SQLite transaction. The existing worker and executor own all research
transitions. The versioned conversation API projects job state and source
references into the thread, and the frontend polls it while a run is active.

## Search routing and user-provided materials

Search stays behind the normalized `SearchProvider` contract. The configured provider can be DuckDuckGo, Tavily, SearXNG, or `auto`; automatic routing tries configured Tavily, then configured SearXNG, then DuckDuckGo when a provider errors or returns no results. Results are normalized before the existing ranking, retrieval, corpus and evidence pipeline. An authority score can prefer a likely primary or official source when search results otherwise tie; it is a discovery heuristic and never establishes claim verification.

The API accepts up to six bounded attachments: plain-text files, text PDFs, supported image formats, and HTTP(S) links. Text and PDFs enter as provenance-labeled sources; image content is sent only to the configured vision-capable model for transcription. OCR-derived text is labeled and excluded from direct verification. The UI strips preview-only data before submission. Request/status APIs return attachment metadata, not base64 or extracted file content. Original file data is retained with the local SQLite job request for restart recovery, so removing a conversation does not necessarily erase its historical linked research run. Attachment deletion follows the linked run's retention/deletion policy.

Search language and answer language are separate request preferences. Search language is passed to adapters; answer language defaults to matching the question. When a translation is requested and the model returns a bounded translation for every selected claim, the report shows each translation alongside the exact verified source-language claim and its resolved citation. If translation is missing, malformed or synthesis is unavailable, FieldNote keeps the exact verified wording and states that the requested language could not be provided. Translation is a presentation aid, not a replacement for source evidence. Reports can be downloaded as Markdown or sent to browser print/PDF; those outputs use the current rendered report and retained source registry.

The Evidence workspace provides local text/provenance search and status filters over retained graph claims, with visible loading, retry, empty and no-match states. Expanding a claim retrieves its exact linked source passages and confidence/provenance metadata. The Analysis workspace lets users select retained claims as immutable recipe inputs, then surfaces result rows, history loading and failures, status, citations, limitations, assumptions and the recipe input checksum. These controls only filter or display persisted records; they do not change verification status or pinned analysis inputs.

## Persistence and recovery

Use SQLite WAL on a local disk with transactional migrations, foreign keys, busy handling and backoff. Phase 2 implements the job repository with a schema migration marker, short `BEGIN IMMEDIATE` write transactions, bounded progress-event rows and monotonic revision compare-and-set updates. Phase 3 starts one local coordinator on API startup to drain durable queued jobs; the service remains the single owner of lifecycle transitions and the revision fence prevents duplicate dispatch. Run bounded independent I/O workers only within the run budget. Keep write transactions short. Atomically commit output, evidence edges, task completion, charged work and event append using a fence token. External calls are at-least-once around a crash. Record reservation and stable effect identity before issuing them, reconcile safely on resume and conservatively account for an uncertain paid call. Reuse completed representations only across authorized scopes. Stage content-addressed blobs in a private temp directory and atomically move them before DB commit. Sweep unreferenced blobs after recovery under a grace period. Document WAL-aware backups and restore checks.

A monotonic run budget applies within a process. Across restart, persisted absolute deadline and recorded consumed resources prevent automatic budget reset. Phase 2 recovers queued work as queued and marks interrupted running work as failed or partial with an explicit recovery event; it never silently reruns or resets a budget. Persist pause state separately and keep the original resource caps. Define deadline behavior explicitly in the policy. Reject obsolete worker commits by revision. Cancellation wins against late partial outputs after it is committed. Continue a terminal run in a new linked run rather than rewriting its report.

## Advanced pipeline

Projects share scoped source versions and immutable claim evidence. Approved relationships materialize from evidence edges into temporal views. Literature review adds scholarly adapters and screening state. Investigation adds entity identity history and timeline assertions. Analysis writes immutable datasets and deterministic recipes. Renderers consume report and dataset revisions. A local scheduler enqueues one occurrence per persisted schedule and time, and change analysis compares committed version pairs. Briefings follow alert eligibility, guardrails and an independent budget. All stages preserve provenance, visibility, replay and expiration semantics.

## Failure and scale

A search provider timeout may trigger an allowed retry or alternate provider. An unavailable model may yield a deterministic result or partial if enough evidence exists. Browser crashes invalidate a temporary session and preserve observations already committed. A PDF timeout produces a typed parser or fetch limitation. Optional export failure never erases a valid answer. A process restart recovers expired leases. A migration failure stops writes and preserves a backup. Users can review provider and stage outcomes without credentials or raw prompts.

Use local structured events and optional OpenTelemetry with redaction before export. Monitor queue age, stage latency, retries, throughput, parse ceilings, dropped events, resource use, coverage and audit defects. Move to PostgreSQL when concurrent writer or shared-workspace evidence warrants it. Add Redis, distributed work queues, an external index or graph store after measured requirements and an operational owner exist.
