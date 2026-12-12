# Implementation roadmap

Phases 1–10 have been implemented in the current delivery history. Later notes and acceptance gaps remain in the sections below; phase completion is not equivalent to a release-ready product.

This roadmap maps existing work to the original authorization order and proposes later phases. Completion is assessed using owning code, tests and end-user behavior. “Present” indicates an implementation exists, with additional verification or repairs listed. User phase authorization and review remain required. Preserve working interfaces and implement one coherent, runnable increment per authorized phase. See [audit](REPOSITORY_AUDIT.md), [catalogue](FEATURE_CATALOG.md) and [acceptance](ACCEPTANCE_CRITERIA.md).

## Current delivery plan

The approved delivery plan groups the original capability milestones below.
Delivery Phase 4 is the [global conversational assistant](CONVERSATIONS.md).
The numbers in the original capability table are preserved for cross-references.

Delivery Phase 9 added bounded memory, scoped context, and [durable monitoring](CONTINUOUS_RESEARCH_SPEC.md). Delivery Phase 10 prepared [authenticated private deployment](../DEPLOYMENT_VERCEL_ORACLE.md). The [final audit](FINAL_AUDIT_REPORT.md) records the observed behavior and remaining release gates.

## Current incremental capabilities

The current checkout also includes configurable search routing (DuckDuckGo, Tavily, optional self-hosted SearXNG, or automatic fallback), a persistent search-language preference, bounded user-provided PDFs/text/images/public links, citation-aware Markdown and print exports, and clearer empty states. These are enhancements to the existing research platform; they do not introduce a general-purpose worker or code execution agent. See [document and media handling](DOCUMENT_AND_MEDIA_SPEC.md), [architecture](SYSTEM_ARCHITECTURE.md), and [security and privacy](SECURITY_AND_PRIVACY.md) for limits and trust boundaries.

SearXNG is optional and is not required for local use. The included Compose service binds only to loopback. Replace `SEARXNG_SECRET` before starting it. A public deployment needs a separately secured internal service endpoint and must not expose unauthenticated SearXNG.

## Original phases

| Phase and objective | Scope and likely owner | Prerequisites | Test and exit criteria | Risk or status |
| --- | --- | --- | --- | --- |
| 1 Scaffold and dev workflow | F01. Backend pyproject, frontend package/Vite, ignore rules and setup. | Existing Git checkout. | Start and health check from clean Windows setup and build frontend. | Present. Lock and clean installation still need proof. |
| 2 Durable platform and recovery | F19. storage/, services/research_jobs.py, models/research.py and local configuration. | 1. | SQLite migration, durable job/progress/result state, recovery, pause/resume/cancel, revision protection and isolated persistence tests. | Implemented in the authorized Phase 2 increment. Multi-process leases and durable budgets remain later hardening. |
| 3 Job lifecycle and autonomous engine | F03/F09/F10/F11. services/research_jobs.py, execution.py and engine tests. | 2. | Durable queued work is automatically drained after startup; bounded planning, search, retrieval, link-following, adaptive follow-up, evidence evaluation and citation-validated synthesis produce complete or honest partial results with trace. | Implemented in the authorized Phase 3 increment; live provider scenarios remain environment-dependent. |
| 4 Search contract and adapters | F04/F46. search/, settings, optional SearXNG and fallback chain. | 2. | Mock success, malformed result, timeout, 429 and credential handling; smoke configured adapter. | Tavily and SearXNG adapters and automatic fallback are implemented; Docker/live SearXNG is not verified here. DuckDuckGo has limited coverage. |
| 5 Public retrieval | F05. web/fetch.py, extract.py and tests. | 4. | Test validated hops, robots, errors, limits and HTML extraction. Verify real permitted HTML. | Present; shared origin limits and DNS deadlines need tightening. |
| 6 Corpus | F06. corpus.py and source models. | 5. | Deduplicate while retaining query, redirect, canonical and content lineage. | Present; versions ephemeral. |
| 7 Model abstraction | F07. llm/ and model config/settings. | 2. | Test malformed output, timeout and credential absence. Run local model smoke. | Present; loopback completion passed. Full local research and reference hardware sizing remain unverified. |
| 8 Plan and task model | F08. planning.py and research models. | 7. | Validate objective coverage, schema and reliable fallback with ambiguous context. | Plan present; independent depth controls later. |
| 9 Shared executor | F09. execution.py and engine tests. | 3–8. | Exercise full public retrieval and failure cases from one service with no fake sources. | Present; bounded shared deadline and partial-result handling. |
| 10 Adaptive exploration | F10. adaptive.py, execution.py and link provenance. | 9. | Counterevidence and missing primary source fixtures produce bounded, distinct follow-up. | Bounded query and link work present; calibrated saturation later. |
| 11 Evidence verification | F12. evidence.py and evidence models. | 6, 9 and 10. | Exact span and entailment fixtures; detect false corroboration and unresolved conflicts. | Exact evidence checking exists; release semantics need calibration. |
| 12 Synthesis and citation | F13. [Claim-based synthesis](SYNTHESIS_SPEC.md) and report model. | 11. | Reject unsupported model additions and verify source passages, locators and timeout fallback. | Complete local PDF case observed. Broader evidence coverage and retrieval reliability remain risks. |
| 13 Budgets and failure recovery | F11. execution config, retry policy and error model. | 9–12. | Whole-run deadline, budgets, typed failures and useful partials across scenarios. | Phase 3 enforces local run caps and preserves diagnostics; multi-process leases remain later hardening. |
| 14 Job API | F14. api/routes/research.py and schemas. | 3, 9, 13. | Submit/list/poll hardening, response caps and old-client compatibility. | Existing API present. |
| 15 Research workspace | F15. frontend/src/App.tsx, research.ts and UI primitives. | 14. | UI submits and resumes viewing jobs; test offline, narrow and desktop. | Present. Confirm visual preferences before substantial redesign. |
| 16 Trace | F16. service progress and frontend trace. | 13–15. | Real events, safe details and action states. | Polling present; durable replay later. |
| 17 Result and sources | F17. Report.tsx, source and finding UI. | 11, 12, 15 and 16. | Report, citation opening, uncertainty and partial view with keyboard. | Present in code; visual and end-user proof needed. |
| 18 Python toolkit | F18. toolkit.py and API docs. | 14. | Same deterministic evidence via CLI test harness, API and Python. Document Python integration. | Python entry point present; packaged versioned SDK later. |
| 19 Additional formats | F20/F46. web/pdf.py and bounded user attachment ingestion. | 5, 6 and 11. | PDF text and page references, limits, malformed/encrypted fixtures and live accessible PDF. | User PDF/text/image/public-link inputs are implemented. Image OCR is model-derived, labeled and not treated as direct verification; rich Office ingestion remains later work. |
| 20 Integrated trust | F36. Network, parser, prompt, API and logging controls. | Controls incremental from initial phases. | Positive and denial primitive tests plus full data-path redaction and API checks. | Partial controls present. Current loopback and parser boundaries require proof before release. |
| 21 Reproducible local release | F37. Setup, configuration docs and supported runtimes. | 14–20. | Clean Windows install, local inference, usable search route, startup and restore checks where applicable. | Setup docs present. No independent reproducibility proof. |
| 22 Live acceptance | F38. End-user scenarios and evidence bundle. | 21. | Run three distinct live questions through local UI, preserve citations and honest failures; record provider/model/date/limits. | Product acceptance unverified. |

The search-language control and attachment UX are available in new research and conversations. Markdown download and print/PDF actions are available from reports. Settings can save search routing and research budgets without requiring an enabled model provider.

Phase 7 is implemented in `backend/app/models/analysis.py`, `backend/app/storage/analysis.py`, `backend/app/services/analysis.py`, the `/v1/analysis` routes, and the Analysis workspace. It provides deterministic, citation-linked comparisons and bounded risk, hypothesis, scenario, trend, and artifact outputs; specialized workflows and continuous intelligence remain later phases.

Phase 8 is implemented in `backend/app/models/workflows.py`, `backend/app/storage/workflows.py`, `backend/app/services/workflows.py`, the `/v1/workflows` routes, and the Workflow workspace. Delegation is bounded and complexity-gated; monitoring, recurring schedules, distributed workers, and account access remain later phases.

## Proposed expansion

| Phase and objective | Features and modules | Dependencies | Testable definition of done | Principal risk |
| --- | --- | --- | --- | --- |
| 23 Durable continuity | F19. storage/, services/, worker/, migration and event contracts. | 13, 16, 22. | Recover checkpoint after process death, pause/resume/cancel and linked continuation. Prove fencing and budget accounting. | Concurrency and unacknowledged provider effects. |
| 24 Public rendered access | F22. access/, browser worker, egress boundary and dynamic extractor. | 5, 20, 23. | Render, search and paginate public fixtures and a permitted real site; verify isolated network and process controls. | Platform restriction gaps and dynamic overhead. |
| 25 Authorized accounts | F33. browser broker, vault adapter, grants and consent UI. | 24, phase-specific security review. | Manual and temporary sessions, expiry, isolation, permission and revocation drill. Run a scoped connector pilot if approved. Decide persistent session independently. | Credentials, terms and mismatched grants. |
| 26 Research memory, audit and depth | F21, F24, F39, F41. workspace/, audit/, depth policy, typed SDK and CLI. | 23 and exposed contracts. | Reproduce saved evidence with access enforcement, replay a citation defect, verify preset override and client parity. | Stale snapshots and incompatible contract changes. |
| 27 Documents and exports | F23, F40. parser workers, report schema, export renderers and document center. | 19, 20, 23 and 26. | Safe format fixtures, layout/locator verification, file open and citation checks across supported formats. | Layout fidelity, rights and Windows renderer dependencies. |
| 28 Scholarly and investigative workflows | F25, F26, then F30, with approved F43 adapters. scholarly/, investigations/, workflow templates and adapter contracts. | 26 and 27; consented integrations need 25. | Replay review, identify namesakes safely, run workflow fixtures including a one-time regulatory brief, cite primary records and document data coverage. Recurrence is phase 31. | Entity errors, biased coverage, licensing and API limits. |
| 29 Temporal evidence graph | F27. knowledge/, temporal queries, source revision and graph view. | 26 and 28. | As-of reconstruction, scoped cross-project recall and proven cited relationships. | Incorrect merges and side-channel leakage. |
| 30 Advanced analysis and knowledge outputs | F28, F29, F42. analytics/, visuals/, media registry and export views. | 26 and 27; optional graph overlays after 29. | Reproduce computations, verify access and evidence labels, check visuals and appropriate reuse. | False precision and misleading inference or rights. |
| 31 Continuous research and proactive intelligence | F31, F32, optional F44. monitors/, schedule runner, diff, alert and briefing views. | 23, 24, 26, 29. | Restart and catch-up drill, meaningful-change cohort and permission-scoped alerts/delivery. | Schedule drift, alert fatigue and unattended data flow. |
| 32 Experiments | F34, F35, F45. retrieval benchmarks, model workers and multimodal prototypes. | Appropriate 29–31 outputs and separate approval. | Evaluate predeclared quality/latency/cost and data-policy criteria against mainline. Document go/no-go. | Complexity and harm without meaningful benefit. |

Finish each authorized phase with focused tests, build when relevant, live checks when possible and verified Git scope. Stage only that phase's files after review. Use a conventional commit and report exact hash, failed/unrun checks and unresolved acceptance. Adopt later dependencies only with the applicable phase approval. Proposals may be reduced or delayed using measured evidence and recorded scope decisions.
