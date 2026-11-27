# Advanced capability expansion

Priorities are per feature, with prerequisites and phase identifiers in the [catalogue](FEATURE_CATALOG.md). The capabilities below extend research, evidence, continuity and knowledge production. They reuse the same engine, authorization, state and evaluation as public research. Every scheduled or manual operation has a bounded purpose and research output.

## A1 Investigation and intelligence mode • P2 • High • Phase 28

**Problem and behavior.** Analysts need an intelligible account of how organizations, events and entities changed over time. A guided investigation takes a subject, jurisdiction, date range and permissible source categories. It builds a timeline, proposes relationships and shows the primary origin and evidentiary chain for each edge. Branches distinguish leads, disputes and corroborated assertions.

**Features and architecture.** F26 adds entity and organizational dossiers, alias review, historical reconstruction, timeline, source tracing and evidence trees. Resolve authoritative identifiers first, then propose candidate aliases for human review. Each edge contains relation type, time interval, direction, evidence and reviewer decision. A bounded date-aware plan queries filings, archives and authorized sources, then compares observation dates with effective dates. Data includes registries, filings, archive captures, named mentions, relationship hypotheses and scope exclusions.

**Solutions and dependencies.** OCCRP Aleph documents structured entities and investigative datasets. ICIJ Datashare offers document exploration. EDGAR publishes filing APIs and archives provide historical snapshots. These are specialized sources or references with separate use terms. FieldNote adds cross-source claim-to-edge traceability. Use native capability and direct authoritative identifiers before considering external entity resolution. [Aleph](https://docs.aleph.occrp.org/) · [ICIJ Datashare](https://datashare.icij.org/) · [EDGAR](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) · [Archive-It CDX](https://support.archive-it.org/hc/en-us/articles/115001790023-Access-Archive-It-s-Wayback-index-with-the-CDX-C-API)

**Privacy and acceptance.** Keep private-person profiling, surveillance, sensitive attributes and unsupported allegations outside automatic dossiers. Restrict sensitive snapshots and exports and surface ambiguity. Given two organizations with matching names and conflicting acquisition dates, keep identities distinct, expose date semantics and open evidence for every accepted edge. Run on public or licensed evidence after F21 and F24. The first increment saves run-scoped assertions. F27 later adds cross-session traversal and temporal projection.

## A2 Literature review • P2 • High • Phase 28

**Problem and behavior.** Researchers need to repeat searches, screen papers and trace the strength and origin of findings. Offer exploratory and protocol-led review modes. Record eligibility, databases, date ranges, exact queries, search dates, source limitations and exclusion decisions. Follow backward references and forward citations. Produce a study matrix and identify methodological gaps.

**Features and architecture.** F25 covers scholarly discovery, citation exploration, DOI/PMID normalization, screening, extraction, paper comparison, evidence synthesis and gap identification. Use separate Work, PublishedVersion and Study identifiers. Link preprints, publications, corrections and retractions. Store screened records with reviewer, rationale and eligibility version. Capture population, intervention/exposure, comparator, endpoint, design, effect, CI and page anchors. Keep metadata-only items explicitly distinct. Aggregate only comparably designed studies with reviewed methods and units.

**Solutions and dependencies.** Evaluate OpenAlex for works and citation links, Crossref for DOI metadata and update relations, Europe PMC for life sciences and eligible full text, and Semantic Scholar for a complementary graph. Elicit demonstrates screening/extraction workflows. Litmaps focuses on citation discovery. PRISMA 2020 informs reporting, and Cochrane describes search practices and bias; a checklist helps reporting and requires human judgment. [OpenAlex](https://docs.openalex.org/) · [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) · [Europe PMC](https://europepmc.org/RestfulWebService) · [Semantic Scholar](https://www.semanticscholar.org/product/api) · [Elicit](https://support.elicit.com/en/articles/14759154-systematic-reviews-in-elicit) · [Litmaps](https://help.litmaps.com/) · [PRISMA](https://www.prisma-statement.org/prisma-2020) · [Cochrane chapter 4](https://training.cochrane.org/handbook/current/chapter-04)

**Privacy and acceptance.** Full text follows licenses and access grants. Scope clinical content as evidence review with explicit uncertainty. A fixed cohort includes duplicate preprint/publication, an inaccessible paper and a correction. Re-run the query protocol, reconcile duplicate records and screening counts, cite extracted cells and flag the correction. Phase 28 delivers qualitative synthesis. Quantitative synthesis requires a reviewer and the later F28 analysis capability.

## A3 Continuous research • P2 • High • Phase 31

**Problem and behavior.** Static reports go stale. Let users subscribe to explicit public URLs, feeds or topics. Re-check on a chosen cadence and report added sources, meaningful changed passages, crawl failures and corrected assertions.

**Features and architecture.** F31 adds schedules, checkpointed occurrences, conditional fetch with validators, semantic change review, topic re-search, versioned update reports and new-source alerts. Durable Schedule and Occurrence rows use unique schedule/time keys and a timezone with recorded UTC resolution. Use scope, cadence, quiet hours, thresholds, prior source version and a catch-up policy. Stage raw and normalized diffs. Suppress boilerplate churn and show source versions for each candidate delta.

**Solutions and dependencies.** Visualping documents page monitoring, while Feedly focuses on topic and market intelligence. FieldNote adds claim- and evidence-level impact. Reuse F19, F22, F27 and permitted HTTP/feed endpoints. No continuously running cloud service is assumed for a laptop. [Visualping](https://help.visualping.io/en/articles/4438913) · [Feedly](https://feedly.com/market-intelligence)

**Privacy and acceptance.** Start with public sources and local in-app delivery. Show last successful check and browser limitations. Simulate machine sleep and restart. Deduplicate occurrences, suppress a cosmetic banner change, emit one alert for a meaningful effective-date change, and surface a blocked check. An alert is not emitted for unchanged or inaccessible content.

## A4 Persistent knowledge graph • P2 with P3 engine migration • High • Phase 29 and 32

**Problem and behavior.** People lose connections between projects and cannot tell what was believed on a past date. Query evidence-linked claims and relationships by project, entity and time. Explicit user corrections create revision records.

**Features and architecture.** F27 uses relational entity, alias, relationship assertion, representation version and observation rows with evidence joins and two time axes. Use bounded recursive queries and FTS5 initially. F34 prototypes semantic search and graph infrastructure only after scale or quality measurements. Export a limited JSON representation compatible in concept with W3C PROV entities, activities and agents. Each candidate edge has confidence, status, effective interval, recorded time and retrievable evidence. Cross-session reads require current authorization.

**Solutions and dependencies.** Aleph makes entity relationships visible. Neo4j provides graph traversal and graph modeling. RDF and PROV support interchange and provenance. F21 and F26 supply projects and reviewed assertions. Adopt graph plugins or an external engine only after a retrieval benchmark. [Aleph](https://docs.aleph.occrp.org/) · [Neo4j relationships](https://neo4j.com/docs/ontology-graph-spec/format/reference/relationships/) · [RDF](https://www.w3.org/TR/rdf-concepts/) · [W3C PROV](https://www.w3.org/TR/prov-dm/)

**Privacy and acceptance.** Apply visibility to nodes, edges, counts and queries, including caches. Test an acquisition that changed on a different date from publication. Return different historical snapshots and never expose a restricted edge through traversal or summaries. Reject unreviewed same-name joins in external reports.

## A5 Advanced analysis • P2, scenarios P3 • High • Phase 30 and 32

**Problem and behavior.** A table of facts alone cannot establish comparisons or decisions. Provide criteria, comparable measurements, assumptions, sensitivity and evidence for conclusions. Distinguish hypothesis evidence, observations, computed results and scenario assumptions.

**Features and architecture.** F28 adds comparative analysis, decision matrices, transparent scoring, risk registers, statistical extraction, trends and hypothesis checks. Stage model-proposed fields for validation. Normalize dimensions, units, geography, dates, sample populations and versions. Execute allowlisted, deterministic analysis with versioned inputs and outputs. Use F35 for sandboxed scenario and stronger reasoning experiments, with user-approved assumptions and ranges. Record dataset manifests, missingness, transformation recipes, uncertainty and citation links.

**Solutions and dependencies.** Microsoft Researcher is a report baseline. Elicit provides structured research extraction. A local analysis module with fixed operations is feasible after document tables and provenance. Compare pandas with DuckDB on memory and typed interchange before adoption. [Microsoft Researcher](https://support.microsoft.com/en-au/microsoft-365-copilot/get-started-with-researcher-in-microsoft-365-copilot) · [Elicit reviews](https://support.elicit.com/en/articles/14759154-systematic-reviews-in-elicit) · [DuckDB overview](https://duckdb.org/docs/stable/)

**Privacy and acceptance.** Keep sensitive datasets local unless authorized. Prevent arbitrary code generation/execution, speculative advice posing as verified outcomes and hidden weights. A comparison with currencies, incomparable time windows and missing values reproduces results from the validated recipe and excludes incomparable cells from scores. Hypothesis and risk summaries show alternatives and evidence quality.

## A6 Knowledge production • P2 • Medium to high • Phase 30

**Problem and behavior.** Readers need understandable knowledge artifacts without manually turning raw evidence into charts, timelines, maps or lessons. Choose appropriate formats, preview them and retain links to the underlying findings.

**Features and architecture.** F29 adds diagrams, timelines, charts, maps, glossaries, guides, flashcards and interactive views. Render allowlisted declarative schemas over validated ReportRevision and DatasetRevision. Use statement IDs for nodes, timestamps for events, unit-aware values for charts, documented location precision for maps and claim IDs for learning items. Provide a static fallback, table or text equivalent. Custom executable content is outside the visualization schema.

**Solutions and dependencies.** Vega-Lite demonstrates declarative interactive charts. NotebookLM is a source-centered learning baseline. Start with timelines and comparison charts, then add map and learning formats after usage and accessibility tests. FieldNote's renderer consumes the audited claim and data registry from F23/F28. [Vega-Lite](https://vega.github.io/vega-lite/docs/) · [NotebookLM Help](https://support.google.com/notebooklm/)

**Privacy and acceptance.** Keep third-party basemaps and tiles off for restricted data unless approved. Bound geometry detail and media rights. A screen-reader user can access chart values and source citations, export preserves labels and units, and every factual flashcard answer traces to evidence.

## A7 Research quality assurance • P0 basics, P1 deeper audit • High • Phases 11, 12, 22 and 26

**Problem and behavior.** A convincing report can cite the wrong evidence or mistake syndicated copies for corroboration. Provide an audit that can challenge, reproduce and revise findings.

**Features and architecture.** F12/F13 validate spans and claims in core. F24 adds citation auditing, lineage/dependency clusters, coverage review, contradiction diagnosis and replayable traces. Use deterministic checks for locators, source access, report references and snapshot hashes. Measure support and independence with calibrated reviewer or model judgments. Persist typed activity, inputs, provider provenance, methods, uncertainty and operator actions. Replay against recorded permitted evidence and label live replay changes.

**Solutions and dependencies.** ALCE evaluates answer and citation qualities. DeepResearch Bench evaluates report quality and factual citations. Build a first-party adjudicated audit set because these do not exercise FieldNote's permissions, coverage or persistence. [ALCE](https://aclanthology.org/2023.emnlp-main.398/) · [DeepResearch Bench](https://arxiv.org/abs/2506.11763)

**Privacy and acceptance.** Full traces require retention and review permission. Provide redacted manifests. In a planted syndicated-copy and wrong-page fixture, resolve all links, classify dependency accurately, withhold overstated claims and reproduce the audit from authorized snapshots.

## A8 Research continuity • P1 • High • Phase 23

**Problem and behavior.** Laptop sleep, process exit and rate limits can erase progress. Allow pause, resume, cancellation, checkpoint recovery, incremental work and continuation with explicit state.

**Features and architecture.** F19 adds leased tasks and transactional checkpoints, heartbeat and fencing, cooperative controls, idempotency and replay. Persist attempt, deadlines, charged work, problems, versioned options, cursor and result manifest. Resume the same run for interrupted work. Continuation starts a new run linked to its parent and preserves old findings. Current access and cloud policy are rechecked.

**Solutions and dependencies.** SQLite WAL is the proposed lightweight local foundation. Temporal documents durable execution for future distributed needs. Use F16 event contracts and retain reuse and test fixtures. [SQLite WAL](https://sqlite.org/wal.html) · [Temporal durable execution](https://docs.temporal.io/)

**Privacy and acceptance.** Checkpoint only scoped material in approved stores. Simulated termination after retrieval but before synthesis preserves committed observations and produces one subsequent result. Cancellation and revocation win against late results, and profile secrets never enter the run record.

## A9 Personal research workspace • P1 • Medium • Phase 26

**Problem and behavior.** Research results disappear into history. Provide projects, topic collections, notes, annotations, saved findings, source libraries and explicit cross-project reuse.

**Features and architecture.** F21 persists workspace membership, collections, immutable source version pins, note revisions, bookmarks and full-text indexing. Project views distinguish user notes, prior verification, fresh retrieval and inference. Link rather than duplicate authorized assets. Export records with rights and version metadata. Re-index on delete or permission change.

**Solutions and dependencies.** Zotero's collections/tags provide a reference for reusable organization. Obsidian shows linked-note graph navigation. FieldNote adds claim-level evidence and access-aware freshness. Use F19 storage and source version lineage. [Zotero](https://www.zotero.org/support/collections_and_tags) · [Obsidian Graph](https://help.obsidian.md/plugins/graph)

**Privacy and acceptance.** Deletion revokes live queries and queues cleanup. A pinned passage remains tied to the original version after refresh. A restricted source is absent from other projects' counts, search, exports and passive suggestions.

## A10 Proactive intelligence • P2 • High • Phase 31

**Problem and behavior.** Users need relevant emerging signals rather than raw diff floods. Allow watched topics and sources, bounded investigation of qualifying updates and periodic cited briefings.

**Features and architecture.** F32 consumes F31 deltas. Re-rank by material objective impact, novelty, confidence and freshness. Deduplicate across sources and time windows, open a bounded follow-up DAG and generate briefing facts, disagreements and evidence-linked impact summaries. Save user relevance feedback and justify each signal. Store alert state, cohort, severity, exposure and delivery receipt.

**Solutions and dependencies.** Feedly demonstrates topic-oriented market intelligence and Visualping page-level change alerts. FieldNote should demonstrate better evidence handoff and explanation on the same labeled update set. Use F24 for evidence QA. [Feedly](https://feedly.com/market-intelligence) · [Visualping](https://help.visualping.io/en/articles/4438913)

**Privacy and acceptance.** Explicit subscriptions, bounded cadence, no hidden profiling and local in-app briefing by default. Turning off a watch stops new follow-up jobs. A fixture with six duplicate press stories and a revised primary filing emits one cited briefing and identifies the independent source.

## A11 Specialized research workflows • P2 • High • Phase 28

**Problem and behavior.** Different research questions need different source types, date rules and evidence. Supply bounded templates for competitive intelligence, technical teardown, product comparison, regulatory monitoring, historical reconstruction and investigative analysis.

**Features and architecture.** F30 models template schema, intake, objective defaults, source restrictions, structured output and required citations. Start with product comparison and documented technical architecture, then regulatory and historical workflows. Technical teardown uses published documentation or user-authorized material and compares documented design to measured claims. Regulatory workflows capture jurisdiction, version, publication and effective dates and link new sources through F31 when enabled. Historically dated records preserve observation time and calendar/timezone. Comparative outputs retain currencies, effective dates and methodology.

**Solutions and dependencies.** EDGAR supports public filings. Federal Register and EU Publications Office CELLAR are candidates for authoritative jurisdiction-specific data. Perplexity is a broad research comparison baseline. Initial templates use F24–F26. F28 adds optional quantitative views later. [EDGAR](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) · [Federal Register API](https://www.federalregister.gov/developers/documentation/api/v1) · [CELLAR](https://op.europa.eu/en/web/cellar) · [Perplexity Agent API](https://docs.perplexity.ai/docs/agent-api/migrate-from-sonar/overview)

**Privacy and acceptance.** Use licensed data and region-specific definitions. Route restricted attachments according to grants and detect missing jurisdiction before proceeding. On paired fixtures, a product comparison preserves model variant and price date, a regulatory brief distinguishes proposal from effective rule, and a historical brief cites dated archival captures. The workflow exposes remaining research gaps.
