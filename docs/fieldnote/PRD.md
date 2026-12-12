# Product requirements document

Phase 5 introduces a local project workspace for organizing related conversations and evidence without changing the single-user deployment boundary. Projects make provenance and uncertainty visible and keep global conversations isolated unless explicitly attached.

## Outcomes

FieldNote must answer researchable questions from retrieved evidence and make the basis of each consequential claim inspectable. It must scale effort from a brief verified explanation to a multi-session investigation and generate files when the question or user warrants them. A deadline, inaccessible source or failed model should produce an honest partial result when useful evidence exists.

Primary success measures are materially supported claim rate, citation coverage, scoped objective coverage, successful recovery, useful answer rate and time to first evidence. Track request latency, local resource demand, provider cost, accessibility and false alerts alongside quality. See [Evaluation](EVALUATION_AND_BENCHMARKS.md) for measurement and target cohorts.

## Requirements by outcome

| Area | User-facing requirement | Release scope and reference |
| --- | --- | --- |
| Submit and scope | Ask arbitrary researchable questions, clarify material ambiguity and retain intent, audience, locale, time window and output intent. Recommend and let users override depth. | Core basic intent and budgets. Five configurable presets at production scope. [Depth](UNDERSTANDING_AND_DEPTH_SPEC.md) |
| Discover and retrieve | Use interchangeable search, safe public HTTP, ordinary link traversal and accessible PDFs. Route rendered sites and explicitly authorized private sources through an isolated browser or connector. Show access reasons and unavailable sources. | Public access in core. Public browser and consented access proposed after core. [Access](BROWSER_AND_ACCOUNT_ACCESS_SPEC.md) |
| Investigate | Plan objectives, diversify queries and source types, trace reference chains, investigate counterevidence, replan within budgets and explain why work stopped. | Bounded follow-up in core. Broader intelligence workflows in expansion. [Engine](RESEARCH_ENGINE_SPEC.md) |
| Verify and answer | Track claim-level citations with passage, page or equivalent locator. Show exact supporting evidence, dependency, disagreement, uncertainty, key gaps and grounded partial answers. | Core spans and integrity. Deeper audit and reproducibility in expansion. [Acceptance](ACCEPTANCE_CRITERIA.md) |
| Track and resume | Real signals for current activity and limits. Durable history and recovery for production. Support pause, resume, explicit continuation and future recurring investigations. | Core progress. Checkpoint continuity before scheduled research. [Architecture](SYSTEM_ARCHITECTURE.md) |
| Work with evidence | Inspect source versions, citation details and scope from report and source explorer. Save projects, notes, findings and sources with access-aware reuse. | Core source explorer. Personal workspace and temporal graph later. [Data](DATA_MODEL.md) |
| Produce knowledge | Provide an in-app answer, structured data or rich files when appropriate. Use one verified report model for printable reports, editable documents, comparisons, presentations and educational visuals. | Machine-readable and Markdown exports first, then office formats and advanced visuals. [Documents](DOCUMENT_AND_MEDIA_SPEC.md) |
| Control privacy and cost | Use local or opted-in cloud models with clear destinations, spending limits and source data controls. Handle credentials outside model context. Allow inspection and revocation. | Core controls before live release, gated authenticated access later. [Security](SECURITY_AND_PRIVACY.md) |
| Reuse the engine | UI, HTTP API and Python toolkit share the same contracts. TypeScript client, CLI and webhooks follow contract maturity. | Core HTTP and Python. [API](API_SPEC.md) |
| Monitor changes | Schedule explicitly chosen sources and topics within budgets. Distinguish observed change, analysis and action needed. Deliver in-app alerts and briefings. | P2 after durability, source versioning and alert evaluation. [Expansion](ADVANCED_CAPABILITIES.md) |

## Release boundaries

## Implemented usability additions

The current workspace includes optional SearXNG and automatic search fallback, a saved search-language preference, user-provided PDF/text/image/public-link inputs, and basic report export to Markdown or browser print/PDF. The default product identity remains web research: attachments are additional evidence inputs, not arbitrary file automation, and model vision is limited to labeled transcription. Search-provider fallback may disclose queries to each configured provider in its sequence; the user can select an adapter directly.

- **Core public research** completes the existing 22-phase acceptance path with technical, comparison and document runs on the local UI. It must be usable with local inference and a practical discovery route. A provider key remains an optional integration, while public internet availability and discovery quality remain visible constraints.
- **Production-quality research** introduces durable run history and private workspace, browser fallback for public dynamic sites, explicitly authorized session access, richer extraction and tested standard report formats. Browser isolation is a release gate for authorized sessions.
- **Competitive differentiation** adds guided literature review and investigation templates, temporal relationships, statistical comparison, interactive educational assets and continuous intelligence. Each scope launches independently after its dependency and evaluation gates.
- **Experimental** covers multi-agent planners, broadly automatic entity linking, advanced scenario inference and semantic/graph infrastructure that must demonstrate benefit before becoming defaults.

## Product decisions

Defaults favor proportionate research, clear answers and manual override. User intent can choose intensive research and a concise explanation. Explicit permission is required for new access grants, sensitive cloud transfer and higher spend. The initial deployment supports a single local OS user with a documented loopback boundary. Shared workspaces are a separate product and deployment decision.

An access denial, thin corpus or material conflict remains visible downstream in every output. A user can continue a finished investigation with a new run linked to its parent and review newly retrieved versus previously saved evidence. Product acceptance is evidenced by actual research and source inspection. See [Open questions](OPEN_QUESTIONS_AND_RISKS.md).
