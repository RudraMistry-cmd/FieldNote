# Understanding, depth and progress

Presets set an initial research policy. Users can independently customize explanation detail (brief, normal, extended), audience/technical level, source and provenance criteria, verification rigor and output length/type. Deliverable length never changes the evidence policy by itself. Policy and resolved budgets are visible before starting and recorded in run metadata. Explicit user configuration takes precedence over recommendation within permitted ceilings.

| Level | Purpose and evidence strategy | Suggested initial budget for pilot calibration | Default outcome |
| --- | --- | --- | --- |
| 1 Quick Understanding | One focused objective and a reliable source for consequential facts. | 2 queries, 3 retrievals, 0–1 follow-up, 60 s. | Brief explanation, practical example and essential citations. |
| 2 Clear Understanding | Main distinction and useful context; seek complementary sources for material claims. | 4 queries, 6 retrievals, 2 follow-ups, 180 s. | Readable explanation, terminology and relevant caveats. |
| 3 Detailed Understanding | Decompose mechanisms or comparisons, trace at least one primary source where appropriate, check scope. | 8 queries, 12 retrievals, 4 follow-ups, 6 min. | Structured sections and comparisons. |
| 4 Deep Research | Multiple strategies and primary/secondary targets, relevant documents, counterevidence and material gaps. | 20 queries, 32 retrievals, 8 follow-ups, 20 min. | Detailed report with method, gaps and appendix. |
| 5 Exhaustive Investigation | Maximum practical scope, independent providers and reference chains, authorized browser only as granted, iterative coverage review. | 40 queries, 64 retrievals, 16 follow-ups, 60 min. | Evidence-rich report and useful optional exports. |

These are proposed initial walls and unit caps, not current settings or throughput commitments. A query is a provider request before retries, a retrieval includes page/document work and applicable browser allowance, and follow-ups are incremental requests with a separate bound. Ancillary robots and subresource requests use their own network limits. Retries, model tokens, bytes, parser CPU, spend and concurrency use hard caps. Proposed level 5 goes beyond the baseline settings and requires authorized schema and evaluator changes. Lower capacities or source restrictions should reduce the budget before the run. Canonical evaluation tags record both selected and actual resolved policy.

## Recommendations and changes

A stable single-entity definition defaults to 1 or 2. Comparisons, versioned technical questions and multi-entity reasoning usually start at 3. Material conflict, changing facts and a broad formal deliverable suggest 4. Recommend 5 for explicitly extensive investigations with meaningful source access and user-approved limits. Explain trade-offs and treat risk or time sensitivity as a reason for stronger source criteria, freshness checks and potential escalation. Detect missing comparison dates, underdefined terms and incompatible primary measurements. Ask for a user decision only if the gap changes the question, access grants or authorized resource ceiling.

Mid-run proposals show the gap, example next step, extra time/spend and expected result. Within an authorized budget, reorder work or use allocated follow-ups. Any increase to limits, private access purpose or cloud disclosure needs approval. A declined escalation becomes an explicit limitation, and work continues if feasible.

## What users see

Show chosen policy, step or stage, objectives and statuses, unique discoveries, retrieved versions, parsed documents, verified/corroborated consequential claims, retries, known unresolved items and reason for stopping. Totals come from committed events and sets of IDs. Distinguish run completion from completion of scoped evidence criteria. Unknown totals remain indeterminate. Time predictions are an optional calibration result and include uncertainty. Preserve progress when disconnected and use event cursor replay when available. UI should describe provider cooldown, approval wait, pause and partial outcome with action where appropriate.
