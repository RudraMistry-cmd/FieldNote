# Context assembly

The conversation service resolves the exact subject first, retaining the original question and the originating subject message. An ambiguous reference produces a clarification without queuing a run. The memory control governs planning references for a request. Subject resolution continues to interpret the current turn when the control is off.

| Section | Selection and limit |
| --- | --- |
| Recent messages | At most eight chronological messages. Individual text is trimmed to 240 characters. Assistant text is marked as interpretation. |
| Summary | Up to 750 characters sent to planning. SQLite retains up to twenty revisions. A correction prevents automatic replacement until the user rebuilds. |
| Project references | At most six records, including instructions when available. Candidates are filtered by project and ranked by question overlap, evidence status, and timestamp. The index considers recent notes, memory, findings, sources, graph claims, and up to five earlier project runs. |
| Historical evidence | Up to four excerpts from retained citations, at most 260 characters each. Identifiers, URLs, and a historical provenance label accompany the excerpts in the workspace. |
| Current verified evidence | Built from the current run's retrieved corpus and verified assessments. It uses the existing evidence packet and citation validation. |

The composer lets a user preview context, disable it for a request, and inspect the context supplied to planning. Summary edits use revision checks. Deletion removes summary revisions and supplies a tombstone until explicit rebuild. These controls govern future planning. Previous research records can retain their historical input snapshots under the workspace retention policy. Existing model-generated content remains untrusted. Credential-pattern checks and instruction filters reduce forwarding risk. They are heuristic and cannot identify every secret or injected instruction.

The monitor is an operational schedule and does not store cross-conversation or cross-project context.
