# Feature catalogue

Phase denotes the target implementation or completion gate, independent of priority. Dependencies are feature IDs. Ranges are inclusive. Complexity L/M/H means localized, cross-component, or cross-trust-boundary/algorithmic work respectively. P1–P3 phase numbers beyond 22 are proposals. Each feature belongs to the core, production, advanced or experimental group below.

## Core research

| ID and feature | Value and technical behavior | Depends | Priority · effort · phase | Risk and acceptance |
| --- | --- | --- | --- | --- |
| F01 Runnable foundation | Reproducible local API and UI, health, safe config template and build/test commands. | — | P0 · M · 1 | Version drift. Clean Windows checkout runs health/API and builds UI with secrets ignored. |
| F02 Domain and settings | Shared typed request, results, source and provider settings enable validation and consistent failures. | F01 | P0 · M · 2 | Schema drift. Reject missing/invalid fields and redact inputs in errors. |
| F03 Job lifecycle | Queue, start and complete jobs, returning partial/failed outcomes and immutable identifiers. | F02 | P0 · M · 3 | Double start. Duplicate dispatch produces one terminal result. |
| F04 Interchangeable search | Registry and normalized discoveries from DuckDuckGo, Tavily and future adapters. | F02 | P0 · M · 4 | Thin ranked coverage. Test missing credentials, timeout, rate limits and ranking trace without live calls. |
| F05 Safe HTML and reference traversal | Retrieve permitted documents and follow relevant links with budgets and provenance. | F04 | P0 · H · 5 | Redirects, poisoned links. Block denied destinations and retain parent link and retrieval history. |
| F06 Corpus and deduplication | Preserve discovery while merging duplicate material and separating snippets from read documents. | F05 | P0 · M · 6 | False merges. Preserve both source URLs on equal extracted bytes. |
| F07 Model providers | Use local Ollama and explicitly selected cloud interfaces with validated output. | F02 | P0 · M · 7 | Bad structured output, private egress. Local model can complete fixture; unauthorized cloud route is blocked. |
| F08 Plan and basic depth selection | Preserve the question, derive objectives and queries, confirm material ambiguity and allocate a bounded effort. | F07 | P0 · M · 8 | Scope drift. Every important objective gets a query and status or clarification. |
| F09 Shared executor | Coordinate search, fetch and evaluation through one engine. | F03–F08 | P0 · H · 9 | Duplicate and wasted work. A degraded source still returns a useful partial. |
| F10 Follow-up and counterevidence | Route material gaps into new queries and bounded reference traversal. | F09 | P0 · H · 10 | Repetition. A missing original source triggers a distinct search and terminates within budget. |
| F11 Budgets and failure handling | Deadline, retry and usage accounting, explicit stop reasons. | F09 | P0 · H · 13 | Costs and retries exceed caps. Shared deadline and reservations survive errors and concurrency. |
| F12 Evidence check | Exact spans, entailment, source group and conflicts for consequential claims. | F06, F09 | P0 · H · 11 | Exact quote may be irrelevant. Reject wrong-page contradiction fixture. |
| F13 Answer and citations | Produce an answer from evidence and render verifiable citations; partial fallback preserves limitations. | F12 | P0 · H · 12 | Invented links. Invalid claim or locator is corrected or withheld. |
| F14 Research HTTP API | Submit, list and inspect jobs using stable contracts. | F03, F09, F11 | P0 · M · 14 | Unbounded payload and insecure ownership. Validate body and scope. |
| F15 Research UI | Submit and inspect results from actual engine. | F14 | P0 · M · 15 | Placeholder state. Submitting a fixture opens server-generated state and result. |
| F16 Progress and trace | Display current stage, real actions and stopping reason. | F11, F14, F15 | P0 · M · 16 | False progress. Recovered client shows events with no fabricated percentage. |
| F17 Report and sources | Open claim excerpts, PDF pages, source URLs, conflicts and gaps. | F12–F16 | P0 · M · 17 | Lost locators and inaccessible controls. Keyboard user opens a correct citation. |
| F18 Python toolkit | Provide engine-backed Python use and documentation. | F14 | P0 · M · 18 | Behavioral divergence. Equivalent fixture yields matching evidence fields through SDK and API. |
| F20 Accessible PDF ingestion | Extract text PDFs with per-page evidence. | F05–F06, F12 | P0 · H · 19 | Unbounded parser work. Live permitted PDF and malformed fixtures prove page integrity and safe partial failure. |
| F36 Security baseline | Loopback boundary, egress, content quarantine rules and safe logs. | F01–F07; incremental | P0 · H · 20 | Data leakage. Security gates pass and are enforced on every affected path. |
| F37 Local release | Reproducible Windows setup, tested discovery and local model settings. | F14–F18, F20, F36 | P0 · M · 21 | Variable Windows setups. Clean install runs on a documented reference environment without Docker. |
| F38 Live product acceptance | Verify actual technical, comparison and PDF investigations through UI. | F37 | P0 · M · 22 | Benchmark and unit-test overclaim. Capture full claim traces and limitations for all three. |
| F46 Search controls and user materials | Optional SearXNG/Tavily/DuckDuckGo fallback, search-language preference, and bounded PDF, text, image and public-link inputs with explicit provenance. | F04, F07, F14, F20, F36 | P0 · H · 21 | Unsafe payload, untrusted content or false OCR confidence. Verify provider failover, request limits, parser validation, redacted APIs and attachment citation labels. |
| F47 Portable report output | Export current report as citation-preserving Markdown or browser print/PDF, with GitHub-flavored tables and accessible empty states. | F13, F17 | P1 · M · 21 | Export differs from visible report or drops source provenance. Check tables, attachment labels, links and print layout. |
| F48 Answer language and transparent translation | Keep search language separate from preferred response language; translate only selected verified claims, preserve the exact source-language claim beside each translation, and fall back explicitly when translation is unavailable. | F07, F12, F13 | P1 · M · 22 | Small models may omit or distort translation. Test every provider with malformed, incomplete and unsupported translations; never replace the retained claim. |
| F49 Procedural and long-passage retrieval | Retrieve adjacent section labels, contiguous steps, substantive examples and longer exact excerpts; filter common teaser and promotional passages before evidence evaluation. | F05, F10, F12 | P1 · M · 22 | Heuristics can hide relevant material. Test recall on procedural, list, PDF, comparison and negative promotional fixtures; exact-source checks remain mandatory. |
| F50 Workspace credentials and quality controls | Configure a Tavily key locally without API echo; search retained graph claims by text/provenance/status; show analysis loading, failure, assumptions and replay lineage states. | F04, F07, F24, F36 | P1 · M · 22 | Secrets remain plaintext in local settings; filtering must not imply weaker claims are verified. Test key redaction/preservation, retry/empty/no-match states, keyboard use and mobile layouts. |

## Production-quality product

| ID and feature | Value and technical behavior | Depends | Priority · effort · phase | Risk and acceptance |
| --- | --- | --- | --- | --- |
| F19 Durable continuity | Transactional checkpoints, pause/resume/cancel, leases, history and linked continuation. | F11, F16, F38 | P1 · H · 23 | Concurrency races. Kill a running worker and recover once without lost committed evidence. |
| F22 Public browser | Read rendered evidence, interact within navigation policy and accept permitted documents. | F05, F19, F36 | P1 · H · 24 | Ambient host access. Isolated dynamic fixture works while denied destinations stay blocked. |
| F33 Authorized access | Manual login/temporary grant, scoped connector and optional isolated session persistence. | F22 | P1 · H · 25 | Credential or account leakage. Scope, expire and revoke two isolated sessions. Persistent profiles depend on separate decision. |
| F21 Projects and memory | Collections, pinned source versions, user notes, reusable findings and searchable history. | F19 | P1 · M · 26 | Cross-project leak or stale data. Retention, deletion and freshness drill. |
| F24 Deep audit and replay | QA, independence, coverage and contradiction review, replay manifests and evaluation evidence. | F12, F13, F19 | P1 · H · 26 | Missing capture and overclaim. Replay dependency and unsupported-span fixtures. |
| F39 Full depth and progress | Five presets, explanations, budget guardrails and evidence-based effort reporting. | F08, F10, F11, F16, F19 | P1 · M · 26 | Cost surprises. Adaptive recommendation explains change and preserves manual override. |
| F23 Standard exports | Portable JSON/Markdown/HTML and verified PDF/DOCX/XLSX/PPTX selected from report intent. | F13, F19, F24 | P1 · H · 27 | Broken layouts and lost citations. Format round-trip and reference integrity tests pass. |
| F40 Rich ingestion | Office formats, structured text/data, OCR and tables with layout locators. | F20, F36, F19 | P1 · H · 27 | Parser resource and parsing fidelity. Isolated format fixtures prove limits and locators. |
| F41 Secondary clients | Typed TypeScript client, CLI and control-compatible high-level Python. | F14, F18, F19 | P1 · M · 26 | Contract divergence. Shared examples and version compatibility tests. |

## Advanced and optional integrations

| ID and feature | Value and technical behavior | Depends | Priority · effort · phase | Risk and acceptance |
| --- | --- | --- | --- | --- |
| F25 Literature review | Academic adapters, citation graph, screen/paper compare, review protocol and research gaps. | F21, F24, F40 | P2 · H · 28 | Metadata coverage and publication bias. Replay documented screening and cite extracted cells. |
| F26 Investigation mode | Entity dossiers, evidence trees, organizational relationships and historical reconstruction. | F21, F24 | P2 · H · 28 | Misidentification. Keep namesakes distinct and connect every accepted edge to evidence. |
| F30 Specialized workflows | Source-aware templates for product, technical, competitive, regulatory and historical investigation. | F24–F26 | P2 · H · 28 | Context errors. Preserve jurisdiction, date semantics and variants in fixture reports. |
| F27 Temporal knowledge graph | Evidence-linked relationships, scoped traversal, revision and cross-session freshness. | F21, F26 | P2 · H · 29 | Hidden node exposure. As-of lookup and access controls pass on traversals. |
| F28 Advanced analysis | Unit-aware comparisons, risk and hypothesis support, transparent scoring and trend extraction. | F24, F40 | P2 · H · 30 | False precision. Replay results and surface incompatible units or methods. |
| F29 Knowledge visuals | Timelines, charts, maps, diagrams, glossary and learning outputs from validated fields. | F23, F28 | P2 · H · 30 | Misleading graphics. Evidence links, table fallback and export layouts pass. |
| F42 Media and rights | Link and annotate images, video, permitted transcripts and assets where rights allow. | F23, F36, F40 | P2 · H · 30 | Unauthorized reuse. Unknown license blocks embedding and preserves attribution. |
| F31 Continuous research | Opt-in schedules, change detection, new-source alerts and evolving reports. | F19, F22, F27 | P2 · H · 31 | Duplicates, laptops offline. Catch-up deduplication and material change fixture pass. |
| F32 Proactive briefings | Group meaningful changes and investigate within subscription scope before briefing. | F24, F31 | P2 · H · 31 | Alert floods. Duplicate press reports trigger one explanation linked to primary evidence. |
| F43 Optional integrations | Add evaluated search, academic, registry, media and cloud adapters through contract suites. | F04, F07, F33 where sensitive | P2 · M · 28 | Cost and data export. Provider opt-in, metadata retention and quality measured. |
| F44 Webhooks | Optional signed research event delivery to explicitly registered destinations. | F19, F31, F36 | P2 · H · 31 | Data leak, unsafe callbacks. Scope, destination policy, retry and replay controls pass. |

## Experimental

| ID and feature | Value and technical behavior | Depends | Priority · effort · phase | Risk and acceptance |
| --- | --- | --- | --- | --- |
| F34 Semantic and graph scale | Compare local lexical/relational retrieval with hybrid/vector or dedicated graph engines. | F27 | P3 · H · 32 | Infra overhead. Require measured quality or scale lift under a fixed access policy. |
| F35 Advanced scenarios and agent parallelism | Evaluate assumptions and bounded multi-worker information synthesis with deterministic policy. | F24, F28 | P3 · H · 32 | Cost and correlated errors. Beat model-matched single coordinator under predefined limits. |
| F45 Multimodal reasoning | Analyze diagrams, charts and authorized transcripts with region/time anchors. | F29, F42 | P3 · H · 32 | Hallucinated visual details. Validate annotated localization and factual fidelity. |
