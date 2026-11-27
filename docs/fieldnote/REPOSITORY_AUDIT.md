# Repository audit

Initial inspection used main at 86af4f0. Final baseline checks on 28 November 2026 used b814e22, which changed only frontend identity and workspace files relative to the initial commit. Before this package, Git contained two tracked Markdown files, AGENTS.md and README.md. AGENTS.md carries the 22-phase plan. The audit preserves existing local frontend and configuration work. Environment values and provider credentials are omitted.

| Area | Observed implementation | Limitations and next evidence |
| --- | --- | --- |
| 1–2 Foundation and models | Python package, FastAPI health route, React/TypeScript/Vite, ignored local configuration, Pydantic models and test tooling. | Reproducible clean Windows install and distributable product remain unverified. The current question schema strips whitespace and has a minimum length. Set an explicit upper bound at the next authorized API hardening increment. |
| 3 Jobs | ResearchJobService, process-local store behind a protocol, FastAPI BackgroundTasks, UUIDs, timestamps and terminal outcomes. | Restart loses jobs. The start lock is local to a service. No durable lease, cooperative cancellation or resumable checkpoints. |
| 4 Search | Registry with DuckDuckGo Instant Answer and Tavily. Settings select one adapter for a run. | Tavily returned results in smoke check. DuckDuckGo is useful for limited queries. Need realistic keyless coverage and a bounded multi-provider route. |
| 5–6 Retrieval and corpus | Public-address checks and pinned connection, robots, bounded redirects and body limits, HTML extraction, URL and text deduplication with discoveries. Extracted links enter the bounded frontier. | System DNS timing and cross-job origin coordination need work. Rendered sites, robust extraction and immutable source versions are absent. |
| 7–10 Model, planning and follow-up | Ollama and OpenAI-compatible chat adapter. Structured plan, bounded coordinator, follow-up query pathway and in-page link expansion. A local Ollama adapter completion passed. | Coverage is limited by one configured search provider and caps. No depth control, material-gap queue or calibrated saturation. Full local-model research quality is unverified. |
| 11–12 Evidence and answer | Exact excerpt validation, independence heuristics and evidence labels. Model synthesis and grounded partial fallback. Recent commits preserve PDF pages in fallback. | Exact occurrence establishes locator integrity. Entailment, methodological quality and independence need broader evaluation. Absolute citation validity and safe diagnostics require dedicated checks. |
| 13 Reliability | Configured default thresholds include 180 seconds, eight initial searches, four follow-ups, eight page fetches and one retry. Trace records attempts and budget exhaustion. | Collection checks elapsed time and the runner limits model timeouts. This is weaker than a shared deadline across every stage. Retry eligibility and diagnostic caps need review at max settings. |
| 14–18 API, trace, workspace and toolkit | POST/GET/list routes under /research, progress snapshots and up to 64 events, React polling and local history, report and links, synchronous app.toolkit.research. | No durable event replay or versioned public contract. Local history may outlive server results. Distinguish retained events from completed work. UI build passed. Rendered desktop and mobile acceptance was outside this documentation check. |
| 19 PDF | pypdf text extraction, one-based physical pages and linked page citations. A small public W3C PDF extracted successfully with page 1. | A technical datasheet timed out and other PDF attempts were rejected upstream. Scanned, encrypted, malformed and layout-heavy documents require format-specific validation. PDF processing has no isolated parser worker. |
| 20–22 Trust and release | Current safeguards include validated configuration, robots and public networking checks, and test fixtures. | Validate outbound/browser boundaries, diagnostic redaction, reproducible packaging and three live UI acceptance scenarios before claiming completion. |

## Verification

- Ran the existing backend suite from its virtual environment. **205 passed**.
- Ran the frontend production build with the installed dependencies. **Passed**, including TypeScript.
- In-process FastAPI health returned **200**. Configured live Tavily search returned **three results** for a neutral RP2040 query.
- A loopback Ollama completion with the installed llama3.2:3b model returned nonempty text and the stop finish reason. This checked the adapter. A researched answer with local inference remains a release check.
- Public Python documentation HTML fetched and extracted **9,940 characters**. The [W3C PDF fixture](https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf) yielded **14 characters on physical page 1**. The [RP2040 datasheet](https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf) timed out. A W3C technique example returned HTTP 300 and [NIST AI 600-1](https://nvlpubs.nist.gov/nistpubs/ai/nist.ai.600-1.pdf) returned HTTP 406 through the current fetcher. These outcomes establish a basic PDF path and source-specific retrieval failures. Live UI release scenarios remain unverified.
- The raster app icon at frontend/public/fieldnote-icon.png was inspected. The attachment directory contained the task text. The repository did not provide the authoritative wordmark master or original composite reference.
- The checkout moved during the audit as existing frontend edits were committed. The suite and build were rerun successfully against b814e22.

## Documentation drift

The root README's opening describes evidence, synthesis and PDF as upcoming. Its phase notes then describe shipped pieces. The no-link-following note predates commits d4afbff and 0abc69f. Use current code and this audit for status and the root README for setup. This package keeps the existing README intact.

Historical anchors include 0044190 for the foundation, 106a837 for live trace, 2562d15 for the toolkit, 8c21f53 for PDF, 0abc69f for link traversal, and 86af4f0 for page-linked synthesis fallback.
