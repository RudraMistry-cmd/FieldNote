# FieldNote product blueprint

Project workspaces are specified in [PROJECT_WORKSPACE_SPEC.md](PROJECT_WORKSPACE_SPEC.md) and [MEMORY_ARCHITECTURE_SPEC.md](MEMORY_ARCHITECTURE_SPEC.md).

Proposed for product and engineering review • 28 November 2026

FieldNote investigates questions, retrieves and tests evidence, and produces traceable answers and research assets. This package records the intended product, proposed technical design, and evidence needed to authorize each implementation increment.

| Start here | Use it to |
| --- | --- |
| [Executive summary](EXECUTIVE_SUMMARY.md) | Review the baseline, delivery sequence and decisions needing approval. |
| [Product vision](PRODUCT_VISION.md) | Understand the audience, positioning and FieldNote identity. |
| [PRD](PRD.md) | Review requirements, scope and release boundaries. |
| [Feature catalogue](FEATURE_CATALOG.md) | Trace features, priorities, dependencies, phases and acceptance. |
| [Advanced capability expansion](ADVANCED_CAPABILITIES.md) | Evaluate the eleven added capability areas and their release gates. |
| [Competitive analysis](COMPETITIVE_ANALYSIS.md) | Consult source-backed product and technology comparisons. |
| [Technical requirements](TRD.md) | Find engineering contracts, nonfunctional requirements and operating targets. |
| [System architecture](SYSTEM_ARCHITECTURE.md) | Trace components, data flow and failure boundaries. |
| [Data model](DATA_MODEL.md) | Read entity, evidence, persistence and provenance contracts. |
| [Research engine](RESEARCH_ENGINE_SPEC.md) | Implement the research lifecycle and stopping rules. |
| [Claim-based synthesis](SYNTHESIS_SPEC.md) | Review evidence packets, citation resolution, recovery and live provider verification. |
| [Understanding and depth](UNDERSTANDING_AND_DEPTH_SPEC.md) | Define presets, overrides and observable progress. |
| [Browser and account access](BROWSER_AND_ACCOUNT_ACCESS_SPEC.md) | Design public and authorized access, including consent and revocation. |
| [Documents and media](DOCUMENT_AND_MEDIA_SPEC.md) | Define format support, permissions and export verification. |
| [API and SDK](API_SPEC.md) | Review current compatibility and proposed interfaces. |
| [Security and privacy](SECURITY_AND_PRIVACY.md) | Review trust boundaries, control requirements and release gates. |
| [UI and UX](UI_UX_SPEC.md) | Review workspaces, navigation, accessibility and brand assets. |
| [Evaluation and benchmarks](EVALUATION_AND_BENCHMARKS.md) | Establish measurable quality, cost and reliability baselines. |
| [Implementation roadmap](IMPLEMENTATION_ROADMAP.md) | Map existing phases and proposed phases to modules, tests and exit criteria. |
| [Acceptance criteria](ACCEPTANCE_CRITERIA.md) | Verify research, security, export and advanced capability scenarios. |
| [Open questions and risks](OPEN_QUESTIONS_AND_RISKS.md) | Review unresolved choices and their owners and gates. |
| [ADR recommendations](ADR_RECOMMENDATIONS.md) | Compare proposed choices and revision triggers. |
| [Repository audit](REPOSITORY_AUDIT.md) | Find observed code, history, check results and documentation drift. |
| [Final audit report](FINAL_AUDIT_REPORT.md) | Review the tested release candidate, evidence, and release blockers. |
| [Acceptance matrix](FINAL_ACCEPTANCE_MATRIX.md) | Track procedure, observed behavior, and issue IDs by phase. |
| [Bug register](BUG_REGISTER.md) and [manual acceptance](MANUAL_UAT_GUIDE.md) | Review triaged issues and record an independent acceptance run. |

## How to read the package

The audit describes the inspected checkout. The PRD establishes proposed product scope. The catalogue owns feature priority and phase. Specialized specs own behavior and interfaces. The roadmap implements them through the authorization rules in [AGENTS.md](../../AGENTS.md). The existing [repository README](../../README.md) contains setup instructions and historical phase notes. Consult the audit for discrepancies between those notes and current code.

P0 is core research, P1 is production-quality product, P2 is competitive differentiation, and P3 is experimental. Numbered phases 1–22 preserve the existing order. Phases 23 onward are proposals. Targets and recommendations await product review.

## Assignment coverage

| Assignment sections | Main references |
| --- | --- |
| 1–3 Identity, vision and competition | [Vision](PRODUCT_VISION.md), [PRD](PRD.md), [Competitive analysis](COMPETITIVE_ANALYSIS.md) |
| 4–6 Access, intelligence engine and depth | [Access](BROWSER_AND_ACCOUNT_ACCESS_SPEC.md), [Engine](RESEARCH_ENGINE_SPEC.md), [Depth](UNDERSTANDING_AND_DEPTH_SPEC.md) |
| 7–9 Documents, media and data | [Documents and media](DOCUMENT_AND_MEDIA_SPEC.md), [Data model](DATA_MODEL.md) |
| 10–14 Memory, worker and model choices, persistence and saturation | [Architecture](SYSTEM_ARCHITECTURE.md), [Engine](RESEARCH_ENGINE_SPEC.md), [Technical requirements](TRD.md), [Expansion](ADVANCED_CAPABILITIES.md) |
| 15–18 Trust, UX, API and technology | [Security](SECURITY_AND_PRIVACY.md), [UX](UI_UX_SPEC.md), [API](API_SPEC.md), [ADRs](ADR_RECOMMENDATIONS.md) |
| 19–23 Benchmarks, classification, roadmap and quality rules | [Evaluation](EVALUATION_AND_BENCHMARKS.md), [Catalogue](FEATURE_CATALOG.md), [Roadmap](IMPLEMENTATION_ROADMAP.md) and this index |
| 24–26 Product principles, product acceptance and immediate assignment | [PRD](PRD.md), [Acceptance](ACCEPTANCE_CRITERIA.md), [Audit](REPOSITORY_AUDIT.md), [Executive summary](EXECUTIVE_SUMMARY.md), [Decisions and risks](OPEN_QUESTIONS_AND_RISKS.md) |
| Advanced capability expansion | [All eleven capability designs](ADVANCED_CAPABILITIES.md), with staged tests in [Acceptance](ACCEPTANCE_CRITERIA.md) |
