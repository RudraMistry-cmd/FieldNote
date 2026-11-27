# Web Research Agent

Build a local-first, model-independent research application that investigates user questions and produces evidence-backed answers. Keep the existing Python/FastAPI/Pydantic backend and React/TypeScript/Vite frontend. Inspect the owning code, Git history, tests, and configuration before changing behavior.

## Phase authorization and order

Implement only phases the user explicitly authorizes, in the order below. Ask before pulling in a dependency from a later phase. The initial task is an audit of Phases 1–4. Phase 5 requires explicit authorization.

1. Project skeleton and developer workflow
2. Shared domain models and configuration
3. Research job lifecycle
4. Search provider interface and first adapters, including Tavily
5. Webpage fetching and content extraction
6. Research corpus and deduplication
7. Unified local and cloud model interface
8. Research planning and task decomposition
9. Research execution engine
10. Adaptive research and follow-up searches
11. Evidence evaluation and source verification
12. Answer synthesis and citations
13. Research budgets, reliability, and failure recovery
14. Public research API and job status
15. Frontend research workspace foundation
16. Live progress and research trace
17. Source explorer and final report view
18. Reusable Python toolkit and API documentation
19. Additional document formats, including PDF extraction
20. Security and untrusted web content
21. Reproducible local deployment
22. End-to-end acceptance tests

Each phase must leave the app runnable, preserve established behavior, and have a testable definition of done. Review Git status and the diff, stage only phase files, and make a conventional commit once verification passes. Report the commit hash and any failed, skipped, or unverified checks. If Git is absent, verify the workspace root and ignore rules before initializing it. Keep secrets, virtual environments, dependencies, caches, and builds out of Git.

## Engineering and verification

- Keep API routes, services, orchestration, search, retrieval, extraction, model adapters, domain models, and settings focused on their respective responsibilities. Reuse working code, type public Python interfaces, validate inputs, and handle malformed responses and network failures.
- Keep providers interchangeable. Normalize search results while preserving provenance. DuckDuckGo Instant Answers has limited coverage. Keep local model execution usable without cloud keys or paid infrastructure. Use paid providers only with explicit configuration. Explain credential requirements and costs before asking for another key.
- Load optional Tavily credentials from the project-root `.env` as `TAVILY_API_KEY`. Keep `.env` ignored and `.env.example` safe to share. Never print, commit, request in chat, or return credentials through an API. Keep provider errors sanitized.
- Fetch documents over HTTP and respect robots policies, rate limits, provider terms, and access controls. Never bypass authentication, paywalls, or CAPTCHAs. Treat pages and documents as untrusted data. Protect against prompt injection, SSRF, private-network requests, unsafe redirects, oversized responses, malformed documents, unsafe HTML, and secret leakage.
- Add focused pytest coverage for each backend phase and build the frontend when relevant. Mock external dependencies for deterministic success, timeout, rate-limit, malformed-response, and missing-credential tests. Run live smoke tests when network access and configured credentials allow.

## Frontend

Before the first substantial research workspace UI phase, ask for visual references, overall mood, and a preference for a data-dense workspace or a landing-page experience. Carry the agreed direction forward. Use a consistent component library, deliberate typography, colors and spacing, styled interaction states, meaningful empty states, and responsive layouts. Use `motion/react` for purposeful transitions and interaction feedback, typically 150–350 ms, and respect reduced motion. Review the rendered desktop and mobile UI after each UI phase and report specific visual or functional issues.

## Final product acceptance

- A user can submit an arbitrary question and receive a researched answer. The engine interprets and decomposes the question, plans the investigation, searches multiple sources, extracts accessible webpage and supported PDF content, and performs follow-up searches based on gaps in the evidence. It compares findings, surfaces contradictions and uncertainty, and answers the original question using retrieved content.
- Keep source URLs, metadata, and relevant excerpts. Make citations clickable and tie them to the claims they support. Distinguish verified, corroborated, weakly supported, conflicting, and unknown findings. Never fabricate citations or claim coverage beyond the evidence.
- Support interchangeable search and model adapters, including a usable local model configuration and optional cloud models. Handle provider failures and insufficient evidence explicitly. Avoid redundant searches, bound research by clear stopping criteria and budgets, and return useful partial results when possible.
- Connect the frontend, documented HTTP API, and reusable Python toolkit to the same research engine. The frontend must let users submit and monitor jobs, see actual progress, inspect sources and evidence, read answers and follow citations, and understand incomplete research and failures. Do not present placeholder results or simulated progress as working features.
- Before declaring the product complete, run at least three live end-to-end scenarios through the locally running frontend: a technical question, a multi-source comparison, and a question requiring an accessible PDF or document. Verify real external searches, successful retrieval and extraction, follow-up when warranted, preserved evidence, resolving citations, answers that address the questions, and honest partial-failure reporting. Record exact limitations for anything that cannot be verified. Passing builds, unit tests, and phase milestones are insufficient on their own.
