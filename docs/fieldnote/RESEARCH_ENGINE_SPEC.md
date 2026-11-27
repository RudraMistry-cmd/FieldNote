# Research engine specification

## Stage contracts

| Stage | Input → output | Failure and control |
| --- | --- | --- |
| 1 Understand | Question, audience, locale, time window and allowed sources → immutable intent, ambiguity flags, known entities and requested deliverables. | Ask one focused question if plausible interpretations would change access, scope or answer materially. Persist assumptions for reversible ambiguity. |
| 2 Plan | Intent, budget and capabilities → versioned DAG of objectives, hypotheses, source categories, query and reference tasks, dependencies and criteria. | Validate references, acyclicity, size and budget. Retry structured generation within allowance, otherwise use a deterministic minimal plan or return a typed planning failure. |
| 3 Discover | Ready task and permitted providers → ranked leads with observed URL, provider, query, rank, snippet and time. | Normalize malformed rows individually. Honor retryable limits. Label search snippets as discovery. |
| 4 Retrieve | Ranked lead and route decision → retrieval attempt, representation version, structured passages and discovered links. | Enforce policy on each network and parsing operation. Record blocked, unreadable, stale and metadata-only states. |
| 5 Investigate | Claims, citations and new links → proposed follow-up tasks, source origin hypotheses and objective association. | Reject duplicates, cycles and out-of-scope leads. Save denied and deferred candidates with reason. |
| 6 Evaluate | Source versions, snippets from retrieved content, candidate claims → evidence edges, exact locators, lineage groups, contradiction sets and calibrated review outcome. | Reject mismatched excerpts and mark unknown or explain weak support. Contradictory claims retain both supporting chains. |
| 7 Measure gaps | Required criteria and evidence → objective status, unmet conditions and candidate next actions. | Show evidence holes even when funds or source access are exhausted. |
| 8 Follow up | Ranked gap actions with remaining allowances → new plan revision and bounded iteration. | Persist reason, new strategy, changed objective and work charged. Respect permission and budget across revisions. |
| 9 Stop | Objective ledger, frontier, permissions, budget and novelty history → explicit termination reason and unresolved set. | Preserve a useful partial. Wait for approval only on a typed user-action state. |
| 10 Produce | Evidence, report intent and stop reason → validated claim-indexed ReportRevision and eligible artifacts. | Repair once within allowance, then emit exact grounded excerpts and limitations. If evidence is absent, surface the failure or unknown. |

## Task scheduling and scope

Partition a question into mandatory and optional objectives. Each objective records criticality, required freshness, source categories, verification criteria and answer fields. Persist DAG changes append-only. Keep a small ready frontier ordered by expected reduction in material gaps per unit cost, adjusted for source authority, novelty, urgency, access friction and duplication. Deterministic tie-break uses objective ID and normalized lead ID. Fairness yields per-origin slots and reserves work for independent high-criticality objectives before optional leads.

A reference task retains parent URL, parent version, source paragraph, reason, hop count and canonical identity. Canonical is advisory. Normalize equivalent query phrases and retrieval identities conservatively. Keep historical URLs, redirects and original observations. Same-text duplicates may still have distinct dates and publishers. Resolve competing disclosures to the earliest available primary material where possible and record contested origin. Relevance scoring is provisional and explainable.

Examples of follow-up triggers include primary provenance missing, a unit or population mismatch, exact but irrelevant passage, contradicting effective dates and unexamined source types. For a battery energy-density claim, issue distinct tasks to identify its original disclosure, determine cell versus pack basis, find independent replication and check later specifications. Decompose values into quantity, units, conditions, version and date before comparison.

## Evidence semantics

Each independently checkable claim has stable ID, scope and origin. Store claim relations as supports, contradicts, contextualizes, duplicate-of or derived-from. Match verbatim excerpt and exact offsets within the stored representation. Assess entailment separately with version/scope checks and calibrated verifier. Capture publication role, author/issuer identity, method, date, transparency and lineage. Use duplicate content, shared upstream releases and citations to cluster dependent sources. Model judgments can propose links and reviewers can amend them. A cluster id alone provides weak independence evidence unless its rationale is recorded.

| Label | Release interpretation |
| --- | --- |
| Verified | Retrieved passage and locator resolve; a suitable source directly supports this scoped claim and required checks found no material conflict. |
| Corroborated | Verified plus support from the required number of distinct lineage groups, usually two for ordinary claims. |
| Weakly supported | Indirect, stale, low-quality, incomplete or otherwise below verification criteria. Include why. |
| Conflicting | Material disagreement survives alignment of definitions, methodology, date and scope. |
| Unknown | Adequate evidence unavailable or the claim could not be checked. |

A verified label describes evidence support under recorded scope. Claims involving estimation, interpretation or prediction are labeled as inference and use separate assumptions and source links. The current baseline's verified label is closer to exact excerpt anchoring. Upgrade semantics and add tests before presenting the stronger meaning.

## Coverage and termination

Track objective criteria as fulfilled, partial, unmet, blocked or waived by the user. Show a table with required and met criteria, evidence types and independent groups. Optional scoped completeness is weighted fulfilled applicable required criteria divided by weighted applicable required criteria; partially fulfilled criteria receive no automatic full credit. Waivers are listed individually with denominator adjustment. Keep count, novelty and confidence adjacent. Separate a successful stop from frontier exhaustion with gaps. Never use webpage counts as a proxy for comprehensive search.

Provisional saturation rule for Deeper investigations: all material criteria fulfilled, no remaining high-priority contradiction, and two successive distinct strategies produce zero new material evidence units with no promising unvisited lead. A unit changes claim support, independent lineage, coverage, timeline, units or confidence. If criteria remain unmet and the viable frontier is empty, stop with evidence unavailable or diminishing returns and a partial outcome. Moderate stopping can use sufficient evidence once required criteria are met. Hard deadline, explicit cancel, revoked access and budget take precedence over tuning. The run records stop code, criteria snapshot, charged resources and best next step.

The proposal draws on novelty-sensitive information retrieval and work on stopping in systematic-review screening. Screening methods can test coverage within a defined candidate pool under stated assumptions. FieldNote cannot transfer that guarantee to a changing, unknown web corpus. Evaluate the heuristic by checking whether independent reviewers or bounded continuations discover material evidence after the engine proposes a stop. [Clarke et al., 2008](https://cormack.uwaterloo.ca/novelty.pdf) · [Callaghan and Müller-Hansen, 2020](https://link.springer.com/article/10.1186/s13643-020-01521-4)

## Models and workers

Deterministic processing owns security, scheduling, parser bounds, exact matching, index updates, calculations and file checks. A small model may classify intent, rank leads or suggest queries. Stronger models can plan harder work, propose contradiction checks and synthesize. Route per task based on measured schema compliance, context size, latency, cost, data classification and availability. Use one coordinator by default. Parallel independent retrieval and indexing are ordinary workers; experimental model workers share immutable evidence and independent budgets. Compare token use, duplication, disagreement and measurable quality before enabling modular delegation. A synthesis model receives only permitted structured context and has no direct browser, network or credential authority.
