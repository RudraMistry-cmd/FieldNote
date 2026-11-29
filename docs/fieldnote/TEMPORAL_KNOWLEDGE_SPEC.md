# Temporal knowledge (Phase 6)

Claim revisions are append-only and retain their recorded-at timestamp plus optional valid-from and valid-to bounds. The `/v1/graph/as-of` endpoint returns claims recorded on or before a requested timestamp. Corrections create a new revision; older evidence and contradictory claims remain available for audit. Unknown dates are represented as null rather than inferred.
