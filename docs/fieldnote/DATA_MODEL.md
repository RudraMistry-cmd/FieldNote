# Data model and provenance

Phase 5 adds projects, project_conversations, project_research_runs, project_sources, project_findings, project_notes, project_memory, and project_conversions. Foreign keys cascade project artifacts while research_jobs remain historical. Conversion rows retain selected IDs and provenance; secrets and provider credentials are never stored.

Use opaque IDs, UTC observation timestamps, typed effective dates where available, and append-only revisions for published evidence. All workspace rows carry ownership or an enforceable parent key. Separate retrieval identity from the full observed URL (restricted where needed). Enforce foreign keys and scope checks in writes and views. Store small metadata in SQLite and bounded, encrypted-where-required blobs in protected local storage.

| Entity families | Key fields and relationships |
| --- | --- |
| Workspace, Project, Collection, Membership | Workspace owns projects, permissions and retention. Project groups runs, source pins, annotations and saved findings; joins preserve role and time. |
| ResearchRun, Request, PolicyRevision, Objective | Run has immutable question and policy references, optional parent run, state, owner, deadline and stop code. Objective links to criteria, artifact fields and plan revisions. The Phase 2 local job record persists the request, lifecycle state, result/failure payload, progress checkpoint and monotonic revision. |
| PlanRevision, Task, Attempt, Lease, Reservation | Task owns objective, typed operation, dependency edge and idempotency key. Attempt stores epoch, timing, provider observation and charge. Lease includes expiry/fence. |
| ResearchEvent, AuditEvent | Per-run monotonically increasing sequence; typed safe fields, state transition, version, timestamp and limited access metadata. Phase 2 stores bounded progress events in SQLite with the job record. Audit records sensitive actions and decisions with retention policy. |
| Discovery, SourceIdentity, FetchObservation | Discovery tracks query, provider, rank, found-by link and time. Observation tracks request and final URL, redirect chain, status, access route, policy and representation link. |
| RepresentationVersion, Blob, Passage, Locator | Immutable representation holds checksum, origin MIME, extractor version, timestamps, license, rights and sensitivity. Blob is private scoped content. Passage stores exact text, offsets and stable locator. |
| RequestAttachment, AttachmentSource | Bounded request attachment metadata and content are retained with the local job request for recovery. Parsed PDF/text and model-transcribed image material become provenance-labeled sources with extraction method and source kind. Vision OCR is derived, untrusted content and cannot establish direct verification. Public API projections redact attachment bytes and text. |
| Claim, ClaimRevision, EvidenceEdge, LineageGroup | Claim specifies scope, temporal bounds, certainty and origin. Evidence edge links a claim version to a passage with relation, excerpt offsets, support reason and verifier. Group describes dependence and rationale. |
| Report, ReportRevision, Citation, Artifact | Revision references exact claims, coverage, limitations and manifest. Citation identifies passage and report statement. Artifact references revision, renderer, digest, ACL, rights and render checks. |
| AccountConnection, Grant, ProfileRef | Store labels, allowed domains/data classes, purpose, expiry, grant epoch and revocation status. Secret and session materials stay in vault/isolated broker. |
| Work, PublishedVersion, Study, ScreeningDecision | DOI/PMID and alternative IDs, cited work links, retraction/correction status, review protocol, inclusion and rationale. Metadata-only status is explicit. |
| Entity, AliasCandidate, RelationshipAssertion, Note | Authoritative identifiers, reviewed aliases, predicate and valid/recorded time axes. Assertion references evidence. Notes distinguish author text from extraction or inference. |
| DatasetRevision, AnalysisRecipe, Visualization | Preserve units, qualifiers, transform versions, input checksum, rows and cells linked to evidence. Visualization points to dataset/report and static equivalent. |
| Schedule, Occurrence, Diff, Alert, Briefing | Store criteria, timezone, fixed occurrence identity, source version pairs, impact, delivery, declutter fingerprint and follow-up authorization. |

## Local conversations

SQLite migration 3 records conversations and ordered messages. Assistant messages
reference an existing research job, whose lifecycle status and result are projected
into the thread on read. The original question, message relationship, and
bounded prior-question context are stored separately from collected evidence.
See [conversation persistence](CONVERSATIONS.md#data-and-research-behavior).

## Locators and versioning

HTML locators use snapshot passage IDs with heading path, anchor when available, normalized offset and quote fingerprints. PDF locators include physical page and optional printed label, block bbox where available, and version hash. DOCX uses heading/paragraph or table coordinate. XLSX has worksheet, cell and formula/value metadata. PPTX has slide, element and notes metadata. Media can use timecodes or regions and license attribution. A citation resolver checks exact offsets and ownership and opens the pinned excerpt and eligible original URL or safe fallback. Source revision changes never rewrite existing citations.

Publication, access, last verification and asserted valid times differ. Store precision and timezone. Represent unknown start/end explicitly and avoid inventing exact dates. An assertion revision has a valid interval, recorded interval and predecessor ID. A corrected assertion closes the predecessor's recorded interval and appends a new revision. It can revise the effective interval without changing what was known at the time. Use half-open intervals and keep conflicting assertions available to authorized readers. Capture syndicated copies as distinct observations sharing a lineage cluster. Track imported documents as user material and computed results as derived claims with reproducible inputs. Map entities, activities and agents for interoperable exports. [W3C PROV](https://www.w3.org/TR/prov-dm/)

## Transactions and indexing

Create job, initial task and creation event atomically. Phase 2 uses a local SQLite WAL repository with foreign keys, a schema migration marker, transactional job updates and a monotonic revision compare-and-set guard. Advance tasks with fenced compare-and-set on state and revision. Uniqueness on workspace, request identity and idempotency key prevents unintended duplicate enqueue. Index ownership plus commonly queried phase, subject, chronology and citation IDs. Maintain FTS5 over authorized saved passages. Invalidate caches when grant, classification or deletion changes. No global cross-workspace content deduplication for restricted assets. Store reports and exports as versioned records with independent policy evaluation. Deletion removes search visibility immediately and schedules physical cleanup, including orphan blobs and backups according to declared retention. [SQLite FTS5](https://sqlite.org/fts5.html)
