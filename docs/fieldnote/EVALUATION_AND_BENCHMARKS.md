# Evaluation and benchmarks

Use replayable fixtures for regression, live public tasks for ecological validity, and an opt-in governed track for authenticated sources. Public benchmarks measure particular capabilities. Keep scores and experimental conditions separate.

| Benchmark | What it measures and field use |
| --- | --- |
| BrowseComp (2025) | Hard-to-find short facts via live browsing. Measure answer accuracy and retrieval effort; does not reflect long-report quality. [OpenAI benchmark](https://openai.com/index/browsecomp/) |
| BrowseComp-Plus (ACL 2026) | Fixed verified corpus separates retrieval and reasoning from live search drift. Use answer accuracy, recall and oracle-passage comparison. [Paper](https://aclanthology.org/2026.acl-long.1023/) |
| FRAMES (2024) | Factuality, retrieval and reasoning on multi-hop questions. Contrast oracle evidence, default retrieval and end-to-end retrieval. [Paper](https://arxiv.org/abs/2409.12941) |
| SimpleQA (2024) | Short-form single-answer factuality and abstention calibration. Track wrong versus abstained rather than ignoring unanswered items. [OpenAI benchmark](https://openai.com/index/introducing-simpleqa/) |
| GAIA (2023) | Level-graded realistic assistant tasks using reasoning, browsing and tools. Use authorized research-relevant subsets and state exclusions. [Paper](https://arxiv.org/abs/2311.12983) |
| WebArena (2023) | Browser tasks in reproducible website environments evaluated by completion state. Use research-compatible navigation subsets and own session/egress fixtures. [Paper](https://arxiv.org/abs/2307.13854) |
| ALCE (2023) | Long-form answer correctness and citation quality. Apply claim–citation precision and recall with human audits. [Paper](https://aclanthology.org/2023.emnlp-main.398/) |
| DeepResearch Bench I and II (2025–26) | Long-form report quality and claim/citation evaluation; the successor diagnoses performance against detailed expert-derived rubrics. Use report structure and coverage separately from citation checks. [I](https://arxiv.org/abs/2506.11763) · [II](https://arxiv.org/abs/2601.08536) |
| FLARE (2023) | Active retrieval during generation suggests information needed mid-process. Compare FieldNote's explicit evidence-gap triggers with fixed and model-only retrieval using matched budgets. [Paper](https://aclanthology.org/2023.emnlp-main.495/) |

## Internal cohorts

| Cohort | Test structure and primary indicators |
| --- | --- |
| Basic factual | Stable technical facts and neighboring concepts; correctness, claim coverage, latency, proportionate effort. |
| Multi-source comparison | Versioned specs, matching measures and missing units; comparison accuracy and honest omissions. |
| Complex technical | Battery-like large question with objective rubric; scientific method, primary coverage, relevance and uncertainty. |
| Primary-source tracing | Copies and upstream document paths; first valid primary discovery, lineage accuracy. |
| Conflicting sources | Date/unit/population differences and one material unresolved disagreement; explain both sides with calibrated label. |
| Current events | As-of windows and evolving multi-source story; publication vs event time and correction tracking. |
| Long documents | Ambiguous page labels, layout and repeated terms; exact locator, passage and table fidelity. |
| PDF and rich formats | Accessible, scanned, encrypted, rotated, malformed and office fixtures. Score per type and support level. |
| Authorized browser | Local fake accounts, dynamic research and manual login. Test grant isolation, privacy and scoped navigation. |
| Recursive research | Hidden source accessible after a justified follow-up; gap closure and redundant effort. |
| Citation quality | Gold consequential statements and supported/contradicted/irrelevant spans. Score entailment and coverage. |
| Saturation | Explore increasingly redundant strategies; quantify premature stop and wasted steps. |
| Report generation | Explicit mixed deliverables and quick no-export question; artifact correctness, relevance and layout. |
| Recovery | Kill during query, parse, commit and export, restart and revoke. Score lost checkpoints, repeated work and invalid results. |
| Literature and investigations | Controlled study screening and namesake/temporal cases; inclusion consistency, exact evidence and correct entity linkage. |
| Scheduled intelligence | Labeled boilerplate, meaningful update, recurrence and provider failure; precision, recall, duplicates, latency and visibility. |

## Protocol and proposed gates

Use an initial pilot of at least 10 tasks per applicable cohort, version prompts and fixtures, separate tuning and holdout cases, and increase sample size on important classes before comparative claims. Predefine gold objectives, independent lineage, exact evidence and acceptable partial outputs. Two adjudicators review high-impact disagreement and random samples, with rubric and resolution recorded. Keep model judges blinded to system name, calibrate against readers and report agreement. Report confidence intervals or sample size and limitations where intervals would mislead.

Register versions of task, corpus, provider, model/settings, hardware, allowance and access policy. Run static replay and live retrieval separately. Compare fixed queries versus adaptive, HTTP versus rendered fallback, single versus multiple providers, single versus parallel reasoning, and local versus cloud. Record elapsed time, tokens, transacted cost, wall/VRAM use, source diversity and flaky failures. Match source scopes and caps when possible, and publish unmatched affordances. Randomize order for live comparisons and capture dates to account for source drift. Show points on a quality/cost/latency trade-off rather than declaring one system universally strongest.

Suggested pilot gates pending calibration:

- No forbidden access, leaked secrets, cross-account session data or stale worker writes in deterministic security checks.
- 100% persisted citation IDs resolve to authorized versioned locators in fixtures. At least 95% citation entailment and 90% material factual coverage in the first adjudicated public pilot, with denominator and partial outcomes disclosed.
- In paired saturation tests, premature stops under 10% of eligible cases, measured as a reachable substantial improvement found by blinded continuation within the remaining authorized budget.
- Recovery retains 100% committed checkpoints in fault injection. Report duplicate external requests separately when acknowledgements are uncertain.
- Scheduled alert pilot measures at least 85% material-alert precision and 80% material-change recall within the scheduled window on labeled sources, with explicit denied work.
- Track median and p95 latency by preset, first evidence, and cancellation settling time on the target device. Report useful partial rate and factual omissions. Promote only features with accepted trade-offs.

Metric definitions: citation entailment is supported claim–citation pairs divided by cited pairs. Citation coverage is supported material factual statements divided by all material factual statements. Primary-source recall divides located admissible gold originals by eligible originals known to the cohort. Objective coverage uses the documented scoped rubric. Report counts for duplicated material, abstention, irretrievable links and adjudication disagreement. Track a coverage indicator's sensitivity to changed criteria and auditors rather than treating it as web completeness.
