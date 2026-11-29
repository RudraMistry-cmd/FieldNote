# Reproducible analysis (Phase 7)

Analysis is a deterministic projection over retained Phase 6 claims. A request records its kind, dimensions, assumptions, project scope, and selected claim revision IDs. The result stores a SHA-256 input checksum, operation parameters, calculation version, citations, derived values, and explicit limitations. Missing or conflicting evidence remains visible and is never silently imputed.

The current implementation provides comparison, risk, hypothesis, scenario, trend, and dataset-oriented results through `/v1/analysis`. Replay reconstructs the operation from the recipe and rejects changed inputs.
