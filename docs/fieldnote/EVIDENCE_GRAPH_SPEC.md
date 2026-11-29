# Evidence graph (Phase 6)

FieldNote stores verified and corroborated claims as immutable, versioned revisions. Each claim keeps its project scope, recording time, provenance, originating job/conversation, confidence, and temporal validity. Evidence edges retain the source URL, stable source id, exact excerpt, retrieval time, and an optional document locator.

[Claim-based synthesis](SYNTHESIS_SPEC.md) and graph ingestion share exact-passage matching. A synthesis claim ID is scoped to its retained job packet. Graph claim UUIDs are durable across runs and can be traced to the original job and source passage.

Sources with the same normalized extracted-body fingerprint are grouped as repeated or syndicated evidence. The graph preserves every edge while QA reports the dependency so repeated reporting is not mistaken for independent corroboration. Contradictions are retained as unresolved records rather than silently choosing a winner.

The versioned API is exposed under `/v1/graph` for claim inspection, revisions, evidence, lineage, QA audits, coverage gaps, contradictions, entities, relationships, and as-of queries. Relationship assertions require retained evidence edges; aliases remain ambiguous until a user or later workflow resolves them.
