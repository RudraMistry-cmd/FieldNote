# FieldNote release audit

**Audited application revision** `3abf37d1826e43834392323ef0b091ace44dd930`, 30 November 2026. A detached checkout used a dedicated local SQLite database and the production frontend bundle. The regular development API remained on port 8000. The audit API used 8003 and its Vite preview used 5176.

**Release decision** Local development and supervised testing are usable. Reliable autonomous research and private friend-demo acceptance remain incomplete. Public deployment is blocked by the research quality, retention, and operational gates in the [bug register](BUG_REGISTER.md). CrewAI remains outside the implementation.

| Milestone | Commit |
| --- | --- |
| Phase 9 context, summaries, scoped memory and monitors | `a332d2c56c8e3063fbe89a3b354f1bf84ce1f265` |
| Phase 10 authenticated per-seat isolation, deployment preparation and workspace backup | `9f27bc4bbf6853e9c6d603621dd2d5ce6bf5caa7` |
| Audit correction for graph scope and project analysis | `4e1c413e84a7be4c050d3bf99a60b44c22cbb225` |
| Audit correction for incomplete multi-part research status | `3abf37d1826e43834392323ef0b091ace44dd930` |

## Installation, startup, and recovery

- Installed the Python package and dev extras in a fresh virtual environment and installed frontend packages with `npm ci`. The dependency install first ran at `9f27bc4`; the final audited revision has the same manifests and lockfile. The final Windows backend run with `python -m pytest -q` passed **278 tests** in **33.01 seconds**. The frontend command `npm run build` passed.
- Normal Uvicorn startup with `app.main:app` succeeded on the audit port, and Vite preview returned JSON health through its proxy. The regular backend on port 8000 returned `{"status":"ok"}` after the corrected import target was used. Early visible-terminal launch attempts were rejected by the command runner, and a direct visible process launch succeeded after dependency installation.
- Upgraded a database initialized by `9f3f78c` with a sample conversation and a pending research job. The final app reopened both, preserved the job as queued, rebuilt the summary, and reported schema migrations 1–9 with a passing SQLite integrity check. The user's database was outside the probe. Pytest overrides the default database path before application import.
- Deterministic API tests verify separate seat databases, direct-ID denial across all major resource types, strict CORS preflight, oversize and rate responses, sanitized validation errors, one worker per shared database and six in-flight jobs per seat. A restored SQLite snapshot retains the same source URL and exact graph excerpt. Existing fixtures cover interrupted-running and queued-job recovery, worker cancellation, provider timeouts, retrieval denial, PDF text extraction, and checked Markdown links.
- A targeted tracked-history key-pattern scan returned no matches. This was a heuristic scan. User-provided sensitive data in a database, old backups, or logs outside the checkout was outside the scan.

## Live research and browser findings

Configuration was Ollama `llama3.2:3b`, DuckDuckGo Instant Answer search, and a 160-second configured research timeout. The scenarios submitted through the browser produced real planning, search, retrieval, stored evidence, and safe fallback outcomes. The browser evidence folder for this revision is `%TEMP%/fieldnote-release-3abf37d`. The earlier comparison artifacts are in `%TEMP%/fieldnote-release-4e1c413`.

| Scenario | Exact question | Status and timing | Evidence and limitation |
| --- | --- | --- | --- |
| Technical | How do asyncio tasks and asyncio.to_thread inherit Python context variables? Use https://docs.python.org/3/library/asyncio-task.html and https://docs.python.org/3/library/contextvars.html | Partial, 18.16 s, first recorded progress observed at 6.68 s | Run `85eed4f1-0556-4102-8436-239b4382db10`. Eight sources, one matched citation, deterministic evidence synthesis. `unreferenced_prose`. User-provided sources were retrieved. The traced chain included the Python homepage and unrelated documentation. The answer only established native asyncio support. |
| Comparative | Compare SQLite and PostgreSQL for concurrent writes and operational overhead. Use https://sqlite.org/whentouse.html and https://www.postgresql.org/docs/current/mvcc-intro.html | Partial, 45.73 s, first recorded progress observed at 5.05 s | Run `bbf4e8b7-c216-46c4-bf9d-a1d5e3d9743c`. Eight sources, one matched citation, deterministic evidence synthesis. `unknown_claim_id`. Both official entry pages were retrieved. The sole citation was a historical SQLite website example. The answer did not compare the two databases. |
| Document | What five essential characteristics of cloud computing does NIST define? Use the exact definitions and document page in https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-145.pdf | Failed, 167.55 s, first progress 6.60 s | Run `53825d19-250e-4e69-bf9f-4c8039743126`. Eight search timeouts consumed the deadline before a direct fetch. Zero sources or citations. `no_accessible_sources`. Earlier revision `4e1c413` attempted the same URL and recorded HTTP 404. |
| Alternate PDF | What does Guideline 9 of the original WCAG 1.0 document say about device independence? Give the section and the physical page using https://www.w3.org/TR/WAI-WEBCONTENT/wai-pageauth.pdf | Default run failed in 167.47 s. One-search retry was partial in 19.93 s, first progress 6.60 s | Default run `97be2e8a-b1d9-47c1-970f-65c0835b1248` ran out of budget before retrieval. Retry `1acab7aa-049c-4b7c-a17b-a60ee4ffced9` extracted 75,877 characters and matched a citation to physical page 9. The citation described a conformance example and did not answer Guideline 9. `unreferenced_prose` led to deterministic evidence synthesis. |
| Unavailable source | What are Python context variables? Use https://docs.python.org/3/library/contextvars.html and check whether https://docs.python.org/3/library/fieldnote-audit-missing.html is available. | Partial, 24.71 s, first progress 3.39 s | Run `05b899d7-99e2-4573-90a7-0140f4cc555c` recorded HTTP 404 for the unavailable page. It retained seven fetched sources and four exact grounded citations. `unreferenced_prose` led to deterministic evidence synthesis. |

Both runs issued real external search requests. Neither received successful keyless result links. The technical trace recorded malformed provider JSON. The comparison also recorded timeouts. User-provided URLs supplied the starting corpus. Follow-up search and in-page links were separate trace events. The final status guard correctly labeled these multi-part, single-claim reports partial. It does not certify coverage across several claims.

The bounded PDF retry used one initial search, zero follow-up searches, and zero retries. Its artifacts are in `%TEMP%/fieldnote-release-3abf37d-pdf-bounded`. Citation verification compared URL and exact text with retained source records and checked PDF locators where present. These files identify the sources. [NIST publication metadata](https://csrc.nist.gov/pubs/sp/800/145/final) and [W3C original PDF](https://www.w3.org/TR/WAI-WEBCONTENT/wai-pageauth.pdf).

### Exact subject follow-up

The browser submitted “Infinix GT 30 Pro specifications” followed by “How much watt charging does it support?” The final run recorded “How much watt charging does Infinix GT 30 Pro support?” and kept the same originating message. The final two jobs `4c6286c9-ee0a-4b1c-89bd-a8fd9ef13bf3` and `e7e8b0cb-9f31-4165-9bb1-37486879c718` took 13.45 s and 17.19 s. Both failed with `no_accessible_sources`, no evidence, and no citations. On the full-budget earlier run, all ten follow-up queries kept GT 30 Pro. The final bounded follow-up query was “Infinix GT 30 Pro power charging”. Wrong-model source exclusion, explicit switching, ambiguity, and restart passed deterministically. The audit cannot validate a real charging passage.

### Workspace interaction and accessibility

Headful Chrome checked **1440×900**, **1280×800**, **768×1024**, and **390×844** in reduced-motion mode. The checks exercised active workspace navigation, JSON routing for Projects, Evidence, Analysis, Workflows and Monitors, keyboard focus at the monitor scope field, an unchecked opt-in, the memory panel and rebuild action, and no horizontal page overflow on the checked monitor and conversation screens. These paths produced no console errors or failed responses. The workflow browser fixtures independently exercised planned, running, and partial states and readable HTML, non-JSON and malformed-response failures.

The forms use the existing FieldNote controls, forest-green palette, and single-column layout on narrow screens. The mobile navigation wraps to several rows. Manual screenshot review identified low visibility of the light-theme API status on the dark sidebar. The measured color pair has about 1.85:1 contrast. Other full contrast checks, screen readers, 200% zoom, real touch devices, and all interaction permutations remain open.

The hosted frontend build was also exercised with intercepted HTTPS API responses at 1440×900 and 390×844. Keyboard focus, rejected access, successful sign-in, Projects navigation, sign-out, and absence of the fixture access key in persistent browser storage passed. This test did not make requests to a deployed service.

### Live workflow execution

The single-agent SQLite WAL workflow `6783265c-2d67-4ea2-8724-736fbfd8c3d2` finished partial in 76.96 seconds. Its actual child `652b9b95-0aa1-528c-af25-9569c86fcd3f` retained three sources, one citation, and one workflow evidence record. The delegated SQLite journal comparison `2ac6c5be-d300-41cb-814f-c57bdd46933e` was still running at the 100-second browser sampling limit, then completed as partial with 14 evidence edges when read from durable state. All three children were partial with two sources each. Their IDs were `9c67c63e-14f9-501f-83b0-e29f8dc0836e`, `3d7077bc-d60d-5627-84cd-5bdb3c9378f0`, and `26d68eb8-c1cd-5c35-9ba1-8187212ddf48`. The lead retained the partial-prerequisite decision and child limitations. Evidence and elapsed observations are in `workflow-live.json` and `workflow-final.json`.

### Monitoring, availability, and resources

A live selected-source check against the SQLite project website retained 60 observations after about 3.91 seconds. Monitor `1327ba57-6694-41fe-b93e-dca4d48de0d8` moved to its baseline state. Fixture checks cover daylight-saving changes, missed-run coalescing, restart, pause, a cited before/after change, whitespace noise, deletion, and provider or retrieval failure. Cited source-change simulation and live source acquisition are separate checks. A live scheduled topic briefing is outstanding.

The live SQLite WAL topic check `1e28d74c-ced8-47ef-9fb1-0ae8a4408c95` used the local model and completed partial in 28.51 seconds. Its worker job `46c0c3e9-bc94-5f5e-973d-8bdd69b73ec6` retained two sources and one citation after an `invalid_json` synthesis diagnostic. The monitor recorded the retained observation and did not establish a full baseline or issue a change alert. The check data are in `monitor-topic.json` and the test monitor was paused.

The live project-context probe asked “What is SQLite write-ahead logging? Use https://sqlite.org/wal.html” with memory enabled, disabled, and in a global conversation. Only the enabled project request contained saved finding `a9930b5c-2048-4cdf-8d0f-715cb1439d8e`, with its verified status and user-saved provenance. The other two requests recorded empty project context. All three runs retained six sources and one deterministic citation and finished partial with `unreferenced_prose`. The queued runs took 120.39, 155.75, and 199.26 seconds from submission to terminal state, including time waiting for the worker. The job IDs, conversation IDs and outcomes are in `project-context.json` and `project-context-results.json`.

The loaded model showed 3.1 GB, GPU execution, and a 16,384-token context in `ollama ps`. The audit API process used about 101 MiB of resident memory at one sample. The test database reached approximately 680 KB after the technical and comparison investigations and the first monitor baseline. These are point measurements. No multi-seat stress, sustained memory growth, or target Oracle capacity result is available.

## Release triage

### Latest research acceptance check — 2026-12-08

A clean isolated frontend sweep used Google/Tavily and a newly created temporary SQLite database. The comparison “SQLite vs PostgreSQL for concurrent write handling and operational overhead” completed with six exact citations from current official SQLite and PostgreSQL documentation. The technical `asyncio.to_thread` / `contextvars.Context` question remained partial after a Google planning `provider_server` response and one retrieval failure; its answer used secondary sources, so source authority and technical acceptance remain open. The NIST SP 800-145 question initially exposed false coverage: a list introduction was counted as a five-item answer, and an unrelated NIST publication that cited SP 800-145 was allowed to satisfy the page facet.

The coverage correction now binds recognized publication identifiers to source identity, attaches list counts to the list facet, and requires all declared list entries. A fresh post-fix frontend run cited the actual NIST definition and all five characteristics from physical page 6. The answer remained partial because Google returned a malformed synthesis response and two other page fetches failed; deterministic evidence synthesis safely rendered the verified PDF claims. Full backend suite: 448 passed; frontend production build and diff check passed. This does not establish hosted behavior, general technical-answer quality, or client acceptance. The temporary test database was isolated; the legacy JSON archive and the user's regular SQLite database were not altered.

### 2026-12-08 — focused single-API technical recheck

A fresh Google/Tavily service-level run asked what `asyncio.to_thread` does and whether it propagates `contextvars.Context`. Both parsed facets were supported by the fetched official Python asyncio documentation, and the answer cited that passage. A malformed planner response recovered through bounded deterministic queries scoped to the official documentation. This was not a browser or persisted-job acceptance run. The broader two-API context-mutation question and held-out technical comparisons remain open; unrelated results and a query-parameter duplicate of the official page appeared in retained sources. Backend suite: 450 passed; frontend build and diff check passed. Release/client acceptance remains blocked pending full live frontend/hosted scenarios and broader question-coverage quality.

1. Improve local search discovery and protect explicit sources from provider delays. Run the exact GT 30 Pro browser follow-up against real supporting passages.
2. Require evidence for the material facets of a question and prioritize relevant primary links. Re-run the technical, comparison, PDF, and inaccessible-source scenarios together.
3. Pin replay inputs to immutable evidence revisions and define deletion and backup expiry for all copies before public use.
4. Verify authenticated HTTPS, proxy, two-seat capacity and restart on Vercel and Oracle. Complete keyboard, contrast and assistive-technology coverage and independent user acceptance before widening sharing.

No configured cloud provider was invoked because billing and quota authorization were unavailable for this audit. No infrastructure was provisioned. Caddy and systemd were supplied as operator templates but were not run on Oracle. The [acceptance matrix](FINAL_ACCEPTANCE_MATRIX.md) distinguishes fixture, live, and unverified results. The [manual guide](MANUAL_UAT_GUIDE.md) leaves sign-off to the user.
