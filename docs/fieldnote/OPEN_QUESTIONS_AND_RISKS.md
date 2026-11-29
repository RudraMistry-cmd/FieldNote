# Open questions and risks

Phase 5 risk: project context is intentionally bounded and untrusted. Larger histories, graph relationships, and cross-project collaboration remain future work; conversion never automatically promotes assistant text to verified memory.

Decisions below await product review. Phase numbers identify the latest safe decision point. Proposed recommendations are reversible until implementation starts.

| Decision | Proposed direction and evidence needed | Owner and gate |
| --- | --- | --- |
| D01 Local or shared deployment | Adopt single OS user and loopback first. If shared accounts are required early, use a separate architecture review for authentication, tenant scope, storage, auditing and support. | Product and security, before 20/21 release signoff. |
| D02 Keyless discovery quality | Preserve DuckDuckGo Instant Answer. Evaluate permitted self-hosted metasearch, curated feeds and domain indexes against typical prompts. Document coverage and any upstream terms/costs before introducing a dependency. | Product and retrieval lead, before phase 21. |
| D03 Private browsing and accounts | Start public browsing, then ephemeral manual/temporary auth. Decide whether user wants connectors and persistent profiles in first release. Prove Windows egress and storage isolation with positive and denial fixtures. | Product and security, before 24–25. |
| D04 Retention, source rights and cloud transfer | Choose default snapshot and export retention by data class. Decide which private evidence can ever leave the device and whether opt-in is per project or run. Record provider terms and deletion semantics. | Product and privacy, before 23/25/27. |
| D05 Visual direction | Supply authoritative wordmark/reference and variants. Decide overall mood and density, such as research workbench or simpler landing-first path. Preserve supplied emblem and brand character. | Product/design, before substantial UI work. |
| D06 Resource presets | Approve time, spend, context, CPU/VRAM and scheduling ceilings after local hardware benchmark. Decide how to handle paused time and missed occurrences. | Product and engineering, before 23/26/31. |
| D07 Evaluation bar | Confirm baseline cohort, citation thresholds, public competitors, permitted tier use and release evidence packet. Decide whether initial acceptance requires multi-provider coverage or documents the available route. | Product and evaluation lead, before 22. |
| D08 Document quality and licensing | Choose formats for first shipping pack, Windows renderer requirements and verified text vs fixed-layout needs. Decide license provenance and reuse constraints. | Product and platform, before 27. |
| D09 Initial advanced audience | Sequence academic, technical, regulatory and organization workflows by real user cases. Select jurisdictions, source access and limits for sensitive entities. | Product and policy, before 28. |
| D10 Continuous scheduling and delivery | Choose local awake-only execution with catch-up or separately scoped always-on deployment. Approve notifications and default cadence. | Product and privacy, before 31. |

| Risk | Impact and mitigation | Early indicator |
| --- | --- | --- |
| Thin discovery or duplicate syndication | Coverage illusion. Benchmark multiple permitted strategies and record lineage. | Low primary recall and absolute novelty. |
| Exact quote with false entailment | Misleading answer. Enforce method/date alignment and human-adjudicated tests. | Verbatim fixture passes but claim judgment fails. |
| Incomplete evidence before synthesis | Claim-based fallback can survive malformed JSON or an unavailable provider after verification. Thin retrieval and evidence-selection errors can still leave critical gaps. | Empty or off-topic packets, missing comparison dimensions, inaccessible primary sources. |
| Deadlines lost across stages | Unexpected time/cost. Enforce one reservation ledger and shared caps. | Stage overrun, unaccounted provider calls. |
| Sensitive content in tasks or exports | Credential, identity or licensed-document leakage. Control capabilities, logs, storage and generated artifacts. | Redaction/permission fixtures fail. |
| Windows sandbox gaps | Browser release unsafe. Separate worker and get independent validation before account access. | Worker can reach app files or network outside scope. |
| Invalid PDF assumptions | Missed evidence or wrong citations. Store page/fidelity indicators and allow alternatives. | Extraction failure or truncated technical tables. |
| Changing products and APIs | Stale comparisons and regression. Revalidate version/model/region when integrating. | Redirects, deprecations and auth errors. |
| Entity graph contaminates projects | Incorrect relationship, personal harm. Human review ambiguous identity, version evidence and enforce visibility on graph queries. | High proposed merge disagreement. |
| Monitoring noise or misclassification | Lost trust. Test meaningful-change cohorts and allow pause and threshold adjustment. | Alert duplication and false positives. |
| Scope and infrastructure creep | Delay in first useful release. Keep 22-phase core and post-core gates visible. | Paid or distributed dependencies become default without a measured need. |
