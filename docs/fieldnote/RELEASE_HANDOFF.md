# Release remediation handoff

Status on 2026-12-03: **release acceptance remains open**. This note distinguishes browser observations from offline corrections. It does not supersede the [comparison acceptance record](COMPARISON_ACCEPTANCE.md), [remediation verification](REMEDIATION_VERIFICATION.md), or [bug register](BUG_REGISTER.md).

## Verified capabilities and observations

- The existing research path retains sources, exact excerpts, citations, job state, and inspectable diagnostics. The earlier technical, comparison, and document browser runs recorded real retrieval and evidence; their individual omissions and failures remain in the linked reports.
- On `bce2994`, one live PNG/JPEG comparison supported all four requested facets with four citations from a retrieved guide, but was partial after two failed fetches. A later live list/tuple run supported the two mutability facets, and a Grid/Flexbox run supported Grid placement. These narrower successes do not establish general comparison coverage or independent corroboration.
- `b76acb6` added one evidence-driven search for an unanswered material facet, constrained by the existing search, fetch, and deadline budgets. A mocked normal research job retrieved a second page and cited its exact passage. No fresh live provider run has measured this checkpoint's yield.
- The follow-up review fixed duplicate fetch attempts for one URL, excluded rejected credential-bearing URLs from the search trace, handled a malformed search result without discarding the corpus, required both source ID and URL for facet identity, and preserved an earlier verified assessment if a later evaluation downgraded the same finding. These are deterministic regression results, not live provider outcomes.

## Release gaps

- FN-16 is open. IPv4/IPv6 had a relevant retrieved comparison sentence but no accepted finding. List/tuple item access and most Grid/Flexbox dimensions and placement facets remained unanswered in later browser runs. Candidate selection, extraction, and semantic verification each contributed to losses; the retained artifacts do not always isolate model selection from final rejection.
- Several fresh Google model calls failed with server or network errors. Provider instability must be recorded separately from evidence quality. No local inference or fresh network call was made in the latest offline correction, per the user's resource preference.
- The latest follow-up and passage-selection corrections need fresh technical, multi-source comparison, and substantive PDF browser checks on a stable provider. Inspect each final claim against its retained passage, source URL, page locator when present, and material facet. An inaccessible-source case and responsive browser/console checks remain part of release acceptance.
- Hosted reliability, keyless keyword discovery, retention/purge, and other open bugs remain as tracked in the bug register. No feature count, unit-test count, or build result closes those gates.

## Next three work items

1. Retain bounded, sanitized passage candidate IDs, model-selected IDs, rejection categories, and source provenance in audit runs so missing evidence can be located precisely without storing credentials or unsafe raw prompts.
2. Run fresh isolated frontend acceptance with the configured provider when available: technical, comparison, PDF section, and inaccessible-source cases. Record job IDs, budgets, follow-up queries, exact supporting passages, citation resolution, status, and provider errors; preserve failed runs.
3. Fix the measured evidence-loss stage using source-grounded, subject- and criterion-aware checks. Keep unknown or ambiguous support unanswered; verify against held-out paraphrases, wrong versions, misleading headings, and swapped subjects before considering FN-16 resolved.

No push, deployment, saved-provider change, or unrelated feature implementation is part of this handoff.
