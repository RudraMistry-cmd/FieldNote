# Release remediation handoff

Status on 2026-12-04: **release acceptance remains open**. This note distinguishes browser observations from offline corrections. It does not supersede the [comparison acceptance record](COMPARISON_ACCEPTANCE.md), [remediation verification](REMEDIATION_VERIFICATION.md), or [bug register](BUG_REGISTER.md).

## Verified capabilities and observations

- The existing research path retains sources, exact excerpts, citations, job state, and inspectable diagnostics. The earlier technical, comparison, and document browser runs recorded real retrieval and evidence; their individual omissions and failures remain in the linked reports.
- On `bce2994`, one live PNG/JPEG comparison supported all four requested facets with four citations from a retrieved guide, but was partial after two failed fetches. A later live list/tuple run supported the two mutability facets, and a Grid/Flexbox run supported Grid placement. These narrower successes do not establish general comparison coverage or independent corroboration.
- `b76acb6` added one evidence-driven search for an unanswered material facet, constrained by the existing search, fetch, and deadline budgets. A mocked normal research job retrieved a second page and cited its exact passage. No fresh live provider run has measured this checkpoint's yield.
- The follow-up review fixed duplicate fetch attempts for one URL, excluded rejected credential-bearing URLs from the search trace, handled a malformed search result without discarding the corpus, required both source ID and URL for facet identity, and preserved an earlier verified assessment if a later evaluation downgraded the same finding. These are deterministic regression results, not live provider outcomes.
- An opt-in audit trace (`WRA_RESEARCH_AUDIT_TRACE=true`) now retains up to two evidence-selection passes plus packet and synthesis stages in the existing research result debug record. It stores generated passage/claim IDs, fixed rejection/error codes, counts, and a 16-character SHA-256 source identity digest. It omits source text, prompts, model output, URLs, and credentials. The default is off, and older persisted jobs load with an empty trace. A trace explains pipeline decisions; it does not prove that a model chose the semantically best passage.

## Release gaps

- FN-16 is open. IPv4/IPv6 had a relevant retrieved comparison sentence but no accepted finding. List/tuple item access and most Grid/Flexbox dimensions and placement facets remained unanswered in later browser runs. Candidate selection, extraction, and semantic verification each contributed to losses; the retained artifacts do not always isolate model selection from final rejection.
- Several fresh Google model calls failed with server or network errors. Provider instability must be recorded separately from evidence quality. No local inference or fresh network call was made in the latest offline correction, per the user's resource preference.
- The latest follow-up and passage-selection corrections need fresh technical, multi-source comparison, and substantive PDF browser checks on a stable provider. Inspect each final claim against its retained passage, source URL, page locator when present, and material facet. An inaccessible-source case and responsive browser/console checks remain part of release acceptance.
- Hosted reliability, keyless keyword discovery, retention/purge, and other open bugs remain as tracked in the bug register. No feature count, unit-test count, or build result closes those gates.

## Next three work items

1. Run fresh isolated frontend acceptance with the configured provider when available: technical, comparison, PDF section, and inaccessible-source cases. Enable the audit trace only for these isolated jobs. Record job IDs, budgets, follow-up queries, exact supporting passages, citation resolution, status, and provider errors; preserve failed runs.
2. Correlate passage IDs and source digests with the retained corpus inside the isolated audit environment, then trace each unanswered facet through selection, evaluation, packet filtering, and synthesis. The persisted trace alone intentionally contains no passage text.
3. Fix the measured evidence-loss stage using source-grounded, subject- and criterion-aware checks. Keep unknown or ambiguous support unanswered; verify against held-out paraphrases, wrong versions, misleading headings, and swapped subjects before considering FN-16 resolved.

No push, deployment, saved-provider change, or unrelated feature implementation is part of this handoff.
