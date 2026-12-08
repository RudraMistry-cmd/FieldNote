# FieldNote release remediation verification

The [original release audit](FINAL_AUDIT_REPORT.md) remains the baseline. Unsuccessful runs are retained alongside successful probes. The release remains blocked.

## Correction batches

- `9567279` protects explicit URLs with the guarded fetcher before external search, shares a deadline and reserves part of it for evaluation and synthesis, filters site navigation, ranks discovered links, and records facet coverage with citation numbers. Passage selection scans the retained document, including content beyond the former leading-text limit. Exact quote matching, claim support and question coverage are separate checks.
- `c746de4` pins the claim revision and exact evidence records selected with it. The checksum includes that content, the complete canonical request and the calculation version. Replay uses the snapshot and checks its scope, checksum and output before saving. Legacy recipes without a snapshot remain readable and cannot be replayed. Analyses with missing requested inputs explicitly report the gap.
- `d7a1546` retains exact adjacent paragraphs when a heading or signature defines their subject and requires a matching PDF version, section and physical page for a page-specific facet. The first live PDF run exposed an HTML citation that was incorrectly counted toward a page request. Both runs are recorded.
- `8808c69` bases completion on coverage instead of claim count. One source passage can cover multiple material facets. That change exposed a remaining issue in the PDF check when a section heading alone was counted as answering a substantive question.
- `ee2e738` treats a heading as evidence for the section title or physical page. A substantive section question also requires relevant body text.

The coverage check is conservative. Automated matching can leave a relevant passage unclassified. Where item numbering or a section cannot be established from retained text, the facet remains unanswered. A citation can resolve correctly while coverage remains incomplete.

## Live configuration and evidence

The browser runs used isolated data and the existing configured Tavily adapter, without changing the user's environment file or saved provider settings. The audit used Ollama `llama3.2:3b`, a 120-second configured budget, up to two initial searches and one follow-up, with no search retries. Only the configured search credential was passed into the isolated process. No credential value was saved in the audit output.

The JSON reports record original and resolved questions, material facets, search outcomes, attempted URLs and parent links, citation URLs, locators and excerpts, citation numbers per facet, answer mode, timing, final status, and console and network diagnostics.

## First live pass

These runs used `c746de4` and the configured Tavily search adapter. Evidence is in `%TEMP%/fieldnote-remediation-c746de4`.

| Scenario | Job ID | Time | State and evidence |
| --- | --- | --- | --- |
| asyncio tasks and `asyncio.to_thread` | `6eca87d9-3005-48bc-93c7-a11e58b8246f` | 27.87 s | Partial. Three searches found results and six sources were retained. Both propagation facets remained unanswered, with zero citations. |
| SQLite and PostgreSQL | `b5de6af0-8536-45c9-89fc-503c5d670f96` | 32.66 s | Partial. Eight sources and one model-selected citation. PostgreSQL concurrent writes had support. SQLite concurrent writes and both operational overhead facets remained unanswered. |
| WCAG 1.0 PDF, Guideline 9 | `994a42af-e7e5-4ee3-a06a-943d17438397` | 58.22 s | Partial. Eight sources, one deterministic HTML citation with no page. The earlier matcher incorrectly credited its physical-page facet. |
| Usable Python source plus HTTP 404 | `e2fc4d54-f7b9-4636-9e15-1eb23b3cb088` | 23.16 s | Partial. The unavailable URL was attempted and recorded independently. Seven sources and six citations were retained. |
| Ordinary keyword question about RAM and storage | `806377ce-a92c-4746-9a70-2d87fbdc9ec2` | 3.92 s | Failed at planning with `invalid_plan`. No external search was attempted. |
| GT 30 Pro specifications | `02b31aa3-d55e-4fbd-a059-8964103e87c3` | 19.69 s | Partial. Four retained sources and two citations. |
| GT 30 Pro charging follow-up | `6854a8f8-988b-4859-85aa-89da80455cda` | 42.58 s | Partial. The resolved question and sources kept GT 30 Pro. Four sources and two exact cited passages reported 45 W wired and 30 W wireless charging, including an attributed launch announcement. |

The separate keyless run used DuckDuckGo Instant Answer with Ollama `llama3.2:3b` and the same search limits. “What is RAM?” reached retrieval in 35.89 seconds and failed with no accessible source or citation. Job `eeb35179-e5c2-40c5-b7e4-c60adc413b29`. Evidence is in `%TEMP%/fieldnote-remediation-keyless-c746de4`. Tavily provided real discovery for the other scenarios. Usable URLs alone do not establish keyword discovery.

## Follow-up live runs

These runs used the same Ollama and Tavily configuration. The per-run JSON and screenshots are in `%TEMP%/fieldnote-remediation-d7a1546` and `%TEMP%/fieldnote-remediation-8808c69`.

| Revision and scenario | Job ID | Time | State and evidence |
| --- | --- | --- | --- |
| `d7a1546` Python context propagation | `ed1d4ba6-266e-442e-96d4-a33cd08953e3` | 18.50 s | Partial, six sources and one citation. An adjacent signature and paragraph supported `asyncio.to_thread`. Task behavior remained unanswered. The browser recorded one API and two font HTTP 404s during this run. |
| `d7a1546` WCAG 1.0 PDF | `ea69d070-c29d-4dbe-9e8b-e962a1edf076` | 20.47 s | Partial, eight sources and one deterministic citation to physical page 18. The excerpt contained only the section heading. |
| `d7a1546` “What is RAM?” | `e0cd9944-7521-4e25-a82d-c02a87be844d` | 45.68 s | Partial, four sources and two model-selected citations supported the question. Three searches returned results and three retrieval attempts failed. |
| `8808c69` WCAG 1.0 PDF | `5060febc-faf2-4058-810d-f5d0fff4457d` | 20.84 s | The app reported completed with eight sources and one deterministic citation to physical page 18 after `unreferenced_prose`. Manual inspection found that the heading did not answer what the section requires. This run failed the substantive PDF acceptance check. |
| `8808c69` Python context propagation | `7b1e37c2-5cde-439b-b8e4-db8a9b7c464f` | 14.76 s | Partial, six sources and one deterministic citation after `unreferenced_prose`. The `to_thread` facet had support and the task facet remained unanswered. The browser recorded no console errors or failed responses. |

The final PDF correction was checked offline against the retained evidence of both page-bearing live jobs. Both rechecks classified the physical page as supported and the substantive question as unanswered. The live statuses above remain as observed. A fresh browser run demonstrating a substantive PDF answer remains outstanding.

## Deterministic checks and browser inspection

- The final backend suite passed 290 tests with `python -m pytest -q` from `backend`. The focused coverage and execution run passed 17 tests. Fixtures cover slow-search isolation, wrong section/version/model rejection, numbered questions, incomplete comparisons, source provenance, replay changes and missing inputs, project isolation, checksum checks, and backup restoration.
- The final production build passed with `npm.cmd run build` from `frontend`. The initial PowerShell `npm` wrapper failed to parse. The Windows command wrapper ran the same build script. `git diff --check` passed.
- Visible Chrome smoke checks passed at 1440 × 900, 1280 × 800, 768 × 1024 and 390 × 844. At 1440 × 900 and 390 × 844 a targeted check displayed an actual saved job's facet states and used the live analysis API to confirm the unsupported-operation message. The browser harness substituted the saved job for a new submission during the targeted check. It reported no console errors, failed requests or horizontal overflow at either size. The separate live technical run recorded the HTTP failures listed above.
- The final heading change had no frontend code changes. A new final-revision browser capture, screen-reader inspection, hosted services, cloud-model verification and independent user acceptance were outside these local checks. The original matrix still records their release impact.

## Passage and synthesis follow-up

### Where the earlier runs lost evidence

The isolated audit database retained fetched document text, accepted evidence, the synthesis packet and final coverage. The original evidence-selector requests and raw responses were not retained. The candidate sets below were recomputed from the same documents with the recorded code, separately from the accepted claims stored during the actual runs.

| Earlier job | Retrieved text and candidate loss | Accepted evidence and answer loss |
| --- | --- | --- |
| Python `7b1e37c2-5cde-439b-b8e4-db8a9b7c464f` | The fetched Python reference already contained the task behavior, including copying the current context when none is supplied. Document ranking omitted it and supplied the adjacent thread signature and context-propagation paragraph instead. | The evaluator verified the thread passage. It was the only claim in the packet. Deterministic synthesis used it, leaving the task facet unanswered. |
| Database comparison `b5de6af0-8536-45c9-89fc-503c5d670f96` | SQLite's official source contained its one-writer restriction and no-administration statement. Those exact passages were absent among the recomputed candidates. The retained PostgreSQL introduction described concurrency control, with its own material on operational setup still inadequately represented. | Four claims were accepted and passed to synthesis, all about PostgreSQL. Final synthesis selected one. The PostgreSQL concurrency facet had a reported citation and the other three facets remained unanswered. That citation described concurrent reads and writes in general without establishing simultaneous writes. |
| PDF `5060febc-faf2-4058-810d-f5d0fff4457d` | The official PDF contained the requirement about activation through different input devices immediately below its page 18 heading. The recomputed candidate set contained the requirement split into separate lines. | The stored evaluation accepted only the heading. The packet and final deterministic answer each contained it, with page 18. The final rubric correctly requires substantive text for the section contents. |

The corrections retain exact text across wrapped PDF lines, prefer section-opening requirements, keep signature context when it identifies a technical mechanism, ration candidates and packet claims across facets, and reject an adjacent comparison label as evidence attribution. Model selection cannot hide a verified claim that covers a material facet. A deterministic report groups claims under their facet and the existing coverage display identifies unanswered facets. A malformed plan for a narrow question can recover with one derived search phrase under the same deadline and subject checks.

### Configured cloud endpoint availability

The user requested cloud API testing while local resources were in use. The configured Gemini model `gemini-3.1-flash-lite` failed in the planning stage with `provider_server` for technical (`820b8073-58bd-42d1-bab6-97a7fe322dc2`, 6.58 s), comparison (`25ac839b-af9c-4e12-8ea1-0d53e15dd29c`, 6.61 s), PDF (`4f702e11-5b84-4143-8d3c-c4bf5afcb750`, 1.68 s) and holdout (`536286a9-4a75-450a-9d0c-7cc93801eaee`, 14.67 s). Each reached the backend. None sent a search request or retained a source or citation. A minimal request to the same model confirmed Google returned HTTP 503 `UNAVAILABLE`. The API model catalog returned HTTP 200. The saved settings were preserved.

`gemini-3.5-flash-lite` accepted a minimal request through the same Google account and was selected for the isolated audit only. The first pass isolated two more distinct losses.

- The comparison (`75a740f4-b8a1-47f4-8ae1-01ae39a698fb`) selected specific evidence for both subjects. The negation-based verifier conflated clauses about different locking behaviors, including a statement that readers never block writers, and marked three facets conflicting. The final verifier compares opposing propositions within the same supported facet and retains explicit contradiction tests.
- The PDF (`b1350ddf-d31a-4aa9-9909-21e42856fb57`) retrieved the document, selected the wrapped opening requirement and exposed it to evidence extraction as `p1`. Gemini returned a valid empty selection. The final evaluator can retain an exact opening requirement from a user-supplied PDF when document identity, relevance, section membership and physical page are checked. Neither a heading nor an unrelated PDF qualifies.
- Two earlier browser-check attempts used selectors that were ambiguous or pointed at the history list instead of the open report. The final check opens citation details directly on a newly submitted job.

### Fresh browser runs on `a005cb6`

The final run used isolated SQLite data, Gemini `gemini-3.5-flash-lite` and the authorized Tavily search adapter. The research deadline was 125 seconds, with at most four initial searches, one follow-up and no search retries. The recording folder is `%TEMP%/fieldnote-remediation-cloud/final`. Each JSON file records fetched URLs, excerpts and locator checks, the candidate IDs and accepted or omitted passages, the synthesis packet and final facet mappings. Complete fetched text lives in the local audit database.

| Scenario and job | State and timing | Passage-to-facet map and limitation |
| --- | --- | --- |
| Python context propagation `d8aeac11-2243-465e-aa76-a4099c4f2028` | Partial, 21.26 s, 6 sources, 2 citations. Deterministic synthesis after `unreferenced_prose`. | The official Python reference supports task context copying in citation 1 and thread propagation in citation 2. Both facets are supported. Two retrieval attempts failed. |
| SQLite/PostgreSQL `e0262954-aedb-411b-8fca-0ae9190ca23d` | Completed, 27.61 s, 8 sources, 4 citations, model synthesis. | SQLite's official documentation supports the single-writer limit in citation 1 and configuration/maintenance in citation 3. A secondary comparison provides PostgreSQL's row-level write locking in citation 2 and installation and configuration overhead in citation 4. All four facets are covered. |
| WCAG 1.0 PDF `61c55b14-dd1f-4b28-a598-ecabb31390ad` | Partial, 22.72 s, 6 sources, 1 citation. Model synthesis used the exact opening requirement retained by the server after an empty extraction selection. | The physical page 18 citation supports the actual requirement about activating elements via a variety of input devices and provides the requested locator. Two retrieval attempts failed. |
| Holdout, Python lists and tuples `08c18f64-923f-4a90-a419-e33ec80c69e2` | Partial, 44.14 s, 5 sources, 4 citations. Deterministic synthesis after `unreferenced_prose`. | Citations 1–2 cover tuple immutability and 3–4 cover indexing. The cited text mentions both types, but the more qualified subject “Python list” remained unanswered. Selection credited mixed-subject passages only to “tuple” and left list mutability without a candidate. The official Python reference supplied a list item-access candidate that extraction did not select. Three retrieval attempts failed. The holdout failed the facet acceptance check. |

All final citations matched exact retained text and source URLs. The four new browser runs had no browser console errors or failed browser requests. Provider-side fetch failures are reported separately. The fresh Python report allowed its citation to be opened and dismissed with the keyboard at 1440 × 900 and 390 × 844 without horizontal overflow.

The final backend suite passed 297 tests and the focused coverage, extraction, synthesis, execution, and planning suite passed 63. The frontend production build and `git diff --check` passed. Local Ollama inference was skipped by request. The configured model's availability, qualified-subject holdout, and local-model acceptance remain open. The earlier replay correction remains unchanged.

## Offline coverage repair — 2026-12-08

The retained Python context-variable question exposed two separate requested dimensions for each of two APIs. Coverage now expands that form into four API-qualified facets, requires the cited passage to match the named API and the requested behavior, and allocates strict fallback passages across unanswered facets before filling remaining packet slots. Candidate hints, reset-only passages, wrong-API passages, and evidence about mutating an object stored in a context variable do not count as support.

Replaying `tmp/audit-2026-12-07-fetch-priority/job.json` offline with model selection forced to fail retained six claims and six citations. The four facets were all supported: context propagation by `asyncio.create_task`, context propagation by `asyncio.to_thread`, the effect of changes inside the task, and the effect of changes inside the thread. The saved provider diagnostic `server` remains visible; this replay does not demonstrate a live provider or browser run and does not close FN-01.

The first replay across all three retained technical jobs did not finish within 90 seconds. Inspection identified repeated searches through each complete source body for an API identity anchor. Those scans now use only the bounded passage plus source title and URL, preventing unrelated page text from lending its API identity to a generic sentence. The three offline replay runs then completed in 2.74, 3.27, and 1.41 seconds, each retaining five or six citations and supporting all four technical facets. These local timings are diagnostic comparisons, not a formal benchmark.

Verification on the working tree after the performance correction: focused evidence/coverage/fallback tests passed (44); the full backend suite passed (385); `npm.cmd run build` passed; `git diff --check` passed. No provider calls were made. Hosted acceptance and the other technical, comparison, and PDF live scenarios remain outstanding.

## Live browser recheck — 2026-12-08

The planner prompt now requests at most four facets and lower output budget. For a short, non-workflow question only, transient planner timeout/network/server/rate-limit errors can fall back to one deterministic phrase derived from the user's question. The original planning diagnostic and explicit partial limitation are preserved. Workflow jobs, authentication/configuration errors, and questions outside the safe bounded shape still fail explicitly. This allows retrieval to proceed during temporary planner outages; it does not bypass model failures in later evidence stages.

Verification: full backend suite passed (387); frontend production build passed; `git diff --check` passed. A fresh isolated local-model run through the browser (model: `llama3.2:3b`, search: Tavily) completed all three scenarios with zero browser console errors or failed browser requests:

| Scenario and job | State and timing | Evidence and limitation |
| --- | --- | --- |
| Python asyncio context propagation and mutations `61f3ff46-8b9e-4f4e-8645-6255873576d8` | Partial, 54.26 s, 5 sources, 2 citations | Citation URLs and excerpts resolved. Task context copying was supported, while thread propagation and both mutation outcomes were unanswered. |
| SQLite/PostgreSQL concurrent writes and overhead `ed0ef3b5-9efd-4b06-a35f-5027106e71e5` | Partial, 64.21 s, 5 sources, 5 citations | All four requested facets were supported; synthesis omitted verified facet evidence (`omitted_verified_facet_evidence`). |
| NIST cloud characteristics PDF `cb920f28-58dd-45ef-8b1b-b53a667732f2` | Partial, 40.75 s, 3 sources, 0 citations | The valid Legacy/SP PDF URL was provided, but extraction/evaluation retained no usable cited evidence and all facets remained unanswered. |

The transient planner recovery itself is covered deterministically, including rejection for workflows and authentication errors. This live run does not close the research-quality gate: Python facet coverage, synthesis completeness, and accessible PDF evidence remain release-blocking. Temporary browser services were stopped; regular ports 8000/5173 and saved provider settings were not modified.

## Counted PDF list packet correction — 2026-12-08

The next live NIST run exposed a packet truncation: evidence evaluation verified all five characteristics, but the generic 360-character claim cap removed two long definitions before synthesis. Counted-list packet claims may now exceed that cap only when the complete claim matches a source-declared item and exact retained passage; all other claims keep the existing cap. The packet still allows at most six claims.

Focused evidence, coverage, synthesis, and fallback tests passed (62); the full backend suite passed (391). The frontend production build and `git diff --check` passed. A new regression preserves a 500+ character definition and checks that the answer has five resolving citations on physical page 6 and both list-count and page facets are supported.

Fresh isolated frontend job `e0fca83b-cda2-4c87-8c55-cab86cfd8f9c` returned partial after 50.35 seconds with four sources, five citations, and both requested facets supported. Every citation resolved to the supplied official NIST PDF and physical page 6. Ollama returned a malformed synthesis selection; the deterministic renderer retained all five verified definitions. The job correctly remained partial because one page retrieval failed and the synthesis diagnostic was retained. Browser console and failed browser API request counts were both zero. This resolves the previously missing substantive PDF coverage for this specific source-declared list scenario; it does not close FN-01 because live Python facet coverage and other research-quality limitations remain.

The follow-up Python context-propagation job `9ec0506f-4941-4d97-ac4a-3e3638ac8232` returned partial in 36.29 seconds with six sources and one citation. The citation supports only `asyncio.create_task` context copying; three of four facets remained unanswered. The browser had no console errors or failed API responses. Offline candidate inspection found an exact Python.org discussion passage that matched the two `asyncio.to_thread` facets but was omitted by the model's otherwise valid selection. No strict candidate supported the task-variable mutation facet. Search recorded one Tavily failure and retrieval recorded two robots-policy failures. This isolates another safe recovery opportunity: preserve directly verified candidates omitted by a valid, incomplete selector response. The complete NIST list and the detailed Python outcomes are both retained in the ignored isolated audit database.

The bounded selection recovery is covered by deterministic tests using the exact omitted thread behavior passage; it adds that passage only after exact-source, strict facet, subject, and instruction checks, and it leaves unsupported comparison facets to the semantic verifier. User-specified source URLs remain authoritative. A second fresh browser run after the fix (`82693359-2a09-4edf-bf31-758927cc94ce`) returned partial in 24.84 seconds with four sources, one citation, and `provider_server` at evidence evaluation. It retained only the task-copy passage; the thread and two relevant follow-up pages were not successfully collected. Three retrieval failures and one search failure were recorded. All browser API requests succeeded and there were no console errors. This run does not live-verify the new valid-selection recovery path; the missing task-mutation facet remains open.

Offline replay of the preceding live corpus `9ec0506f-4941-4d97-ac4a-3e3638ac8232`, with a deterministic selector that intentionally returned only the task-copy passage, retained the previously omitted exact Python.org discussion passage as a second citation. Three of four facets were then supported: both propagation facets and the `asyncio.to_thread` mutation behavior. The `asyncio.create_task` mutation facet remained unanswered. This validates safe recovery against the actual retained source text but is not a fresh live model/browser acceptance run; the next verification should confirm it when evidence evaluation is available.

## Context-change evidence attribution diagnosis — 2026-12-08

FieldNote's guarded fetcher successfully retrieved the primary [PEP 567](https://peps.python.org/pep-0567/) and [Python `contextvars` reference](https://docs.python.org/3/library/contextvars.html). PEP 567 says changes made by a function run in a copied `Context` are contained there and shows the outside variable retaining its old value. The standard-library reference says `ContextVar.set()` changes are recorded in the current context and that exiting a context reverts those changes. The current `passage_relevant` gate rejects these exact passages for both API-qualified mutation facets because the excerpt does not also identify `asyncio.create_task` or `asyncio.to_thread`; the API-specific pages, in turn, explain context copying/propagation but do not state the mutation outcome in a single excerpt. This confirms a joined-evidence limitation, not a page-fetch failure. Any fix must preserve provenance for both premises and label the caller-effect conclusion as a supported inference; a loose text match must not mark either API facet directly verified. No implementation change was made for this diagnosis.

## Joined-context inference and live provider failure — 2026-12-08

The evidence packet now adds a narrowly defined `inferred` claim for the `asyncio.create_task` or `asyncio.to_thread` caller-mutation facet only when it can join: (1) a directly verified passage supporting that API's context behavior and (2) the official Python `contextvars` documentation's exact passage(s) for copied-context isolation or thread-local current contexts plus `ContextVar.set()` writing to the current context. Each inference retains every exact source excerpt as a separate citation, is visibly worded as “Supported inference,” and adds a packet limitation explaining the reasoning was composed from multiple passages. These claims are packet-only; they are not inserted into directly verified evidence assessments or the persistent evidence graph. Directly supported mutation claims continue to use the direct path.

Offline replay against the retained frontend corpus from job `6fd7c258-3e7d-452c-98e8-f498e89be565` produced four supported facets: the two propagation facets and the `create_task` mutation facet were directly supported; `to_thread` caller mutation was labeled inferred and cited to its API passage plus two exact passages from the official `contextvars` reference. The run remained partial because prior retrieval/provider failures remain attached, and the direct `create_task` mutation source was secondary. This is a retained-corpus replay, not fresh browser acceptance.

A fresh frontend request after this correction (`74f5dc7f-3bda-4c27-a628-cbe9e6b7988c`) reached the configured Google provider but failed during planning with `provider_server`, before search or retrieval. No new provider setting was changed and no Ollama request was made. Focused inference/coverage/synthesis tests passed (24); the complete backend suite passed (417); the frontend production build and `git diff --check` passed. The live end-to-end research quality gate remains open until a provider-backed run confirms the joined-evidence path and broader technical, comparison, and document scenarios.

## Fresh live confirmation of joined-context inference — 2026-12-08

After the planner outage, a fresh Google-backed frontend Investigation on the committed code completed planning, eight searches, retrieval/evaluation, and synthesis. Job `64e148e2-73d6-44b6-8470-9059d24b08df` returned **partial** with five sources and eight citations. All four requested API-by-behavior facets were marked supported: three direct, and `asyncio.to_thread` caller mutation as inferred. Its answer explicitly says “Supported inference” and cites the exact `to_thread` passage plus two separate official `contextvars` passages. All eight citation excerpts matched retained source text and URLs. The browser rendered the inference label and three clickable source citations.

The job remains partial: Google evidence evaluation returned `provider_server`, and three page retrievals failed (unsupported GitHub raw content, one HTTP 404, and one robots exclusion). The strict retained-evidence fallback still produced the four scoped facet results. This verifies the new joined-evidence path in one live run, but not complete research reliability; the `create_task` mutation statement relies on a secondary source alongside the official context-copy documentation. No Ollama request or provider-setting change occurred. Browser console errors were not separately inspected in this run.

## Fresh comparison scope regression — 2026-12-08

The Google/Tavily frontend job `2c7b21ea-c898-4bad-ab8d-162111a3cedf` demonstrated that a use-case qualifier (“for a small team application”) was being merged into the concurrent-writes facet. The parser now separates that explicit use-case phrase from criteria after “across.” Replaying the retained result with current facet parsing and coverage code yields four intended facets, all unanswered; no answer-quality improvement is claimed from this offline replay. The run itself was partial after three failed page retrievals and `invalid_schema` during synthesis. Its lone overhead citation quotes a subjectless sentence from a SQLite-titled source even though the surrounding source paragraph names PostgreSQL. This citation-context ambiguity remains an open release blocker. Focused comparison tests: 33 passed; full backend suite: 419 passed; frontend production build and `git diff --check`: passed. No Ollama was used and no provider settings were changed.

## Comparison citation context follow-up — 2026-12-08

Comparison packet citations now add contiguous, exact source context through the nearest explicit mention of the compared subject when the accepted excerpt is a bare predicate. This avoids presenting the retained sentence “It requires a server, connection management, and ongoing administration” under a SQLite-titled source without its preceding PostgreSQL identification. If expanded context is oversized or triggers the existing untrusted-instruction filter, the packet omits that passage. A focused regression passes, and offline reconstruction of job `2c7b21ea-c898-4bad-ab8d-162111a3cedf` includes the contextual excerpt. Reusing the job’s old citations still leaves all four facets unanswered; fresh provider-backed answer acceptance is not verified. Focused comparison/evidence/synthesis tests: 81 passed; full backend suite: 420 passed; frontend build: passed.

## Fresh comparison after corrections — 2026-12-08

The frontend-submitted Google/Tavily run `036fc946-95cc-49cd-9d84-608395b5caa5` returned partial with five sources. All four facets were correctly decomposed. The packet generated a resolving overhead citation whose exact passage names PostgreSQL despite its comparison-article source title. Google facet verification failed with `provider_server`, three page retrievals failed, and only PostgreSQL overhead was supported; SQLite overhead and both concurrency facets stayed unanswered. The browser displayed an honest partial report and the console error/warning log was empty. This confirms the parsing and citation-context corrections in one live answer but does not meet comparison acceptance.

## Deterministic comparison fallback follow-up — 2026-12-08

The strict fallback previously missed exact, subject-attributed accepted claims phrased as SQLite “single-writer architecture,” “serializes writers,” and PostgreSQL “concurrent reads and writes.” The comparison predicate matcher now recognizes those forms, including a single write transaction, while retaining subject ownership checks. Offline replay through the same fallback/refinement/synthesis/coverage path with simulated Google `provider_server` supports both write facets and PostgreSQL overhead. SQLite overhead remains unanswered because the saved accepted claims do not support it directly. The live result was produced before this correction and remains partial. Focused comparison tests: 37 passed; full backend suite: 423 passed; diff check passed.

## Post-fallback live comparison outcome — 2026-12-08

The fresh frontend run `acc6b55f-b974-4980-b1d6-517d8ad4e840` on the corrected local code reached the correct four-facet plan and real searches but returned no accepted evidence. Four page fetches failed; diagnostic `insufficient_verified_evidence`; all four facets remained unanswered under the explicit limitation. Console errors/warnings were empty. This confirms the parser but does not confirm the deterministic fallback fix in a live run. A previous run `036fc946-95cc-49cd-9d84-608395b5caa5` retained one explicit PostgreSQL overhead citation but was partial with three unanswered facets and `facet_provider_server`. Comparison release acceptance remains failed.

## Thin page-chrome retrieval handling — 2026-12-08

The fetched Thomas Hart database page returned only 94 characters of unrelated site chrome while being labeled `fetched`. The research collector now flags extracts under 24 words as `thin_content` only when they also contain known boilerplate/navigation phrases and have no overlap with the requested facet terms. It retains the source for provenance, increments retrieval failures, and permits the existing bounded follow-up search to seek alternate material. Initial and follow-up fetches are covered; a short RAM definition containing the topic remains `fetched`. The full suite passed 426 backend tests and the frontend build passed. This change reports static-render limitations; it does not make client-rendered article text accessible.

## Live thin-page recovery result — 2026-12-08

Job `a54238b8-854c-4251-b848-5db7c11cc896` verified the thin-content status and bounded retry in the actual frontend. The 94-character article stub was flagged; two follow-up results fetched as real text, and two candidate pages were blocked (robots and HTTP 403). Six sources remained. The evaluator accepted zero claims with diagnostic `insufficient_verified_evidence`, so the UI showed a clear limitation and four unanswered facets. No console errors/warnings. This confirms the diagnostic and alternative-search behavior, not a complete research answer; the sources were still poorly matched to SQLite concurrency and overhead.

## URL-prefixed numbered API comparison — 2026-12-08

The first frontend attempt used an already-loaded backend and retained the old parser, so its malformed facets do not test the source change. After restarting the isolated backend with the correction, fresh job `4527a91a-0efa-4f86-9607-eda4a3f30c4b` decomposed the exact URL-prefixed question into four expected API-by-criterion facets. The report cited exact official Python passages for `asyncio.create_task` copying the current context and `asyncio.to_thread` propagating it. It remained partial: the caller-visible effect of rebinding a `ContextVar` inside each API was not answered, three page retrievals failed, and the provider returned an `unreferenced_prose` synthesis diagnostic before deterministic evidence synthesis. The parser correction is therefore verified live; the technical question is not accepted. Regression and comparison tests passed (39 focused); full backend suite passed (432 tests). No frontend code changed in this parser correction. See [bug register](BUG_REGISTER.md#fn-26--source-url-preambles-and-numbered-api-criteria-corrupt-facet-parsing) and [acceptance matrix](FINAL_ACCEPTANCE_MATRIX.md).

## Joined ContextVar evidence and Google availability — 2026-12-08

The latest parser-corrected run left both rebinding outcomes unanswered. Focused offline tracing found two precise gaps: `copied` did not match the source's “copies” form, and `_context_write_inferences` did not recognize `ContextVar` rebinding. Coverage now normalizes copy/copies/copied, explicitly recognizes context-variable mutation, and gates its labeled inference on a directly supported API-specific premise plus exact official Context semantics. When needed after that premise is supported, the bounded final search targets `docs.python.org/3/library/contextvars.html`. Regressions validate the exact question, both inferred claims, all four coverage statuses, and the targeted follow-up. Focused tests: 46 passed; full backend suite: 434 passed.

With external model calls disabled, FieldNote's guarded fetcher retrieved the live official asyncio and contextvars pages. A deterministic replay used the exact API sections as direct assessments, joined the official Context passages into two explicitly inferred claims, and produced all-four-facet supported coverage with exact citations. This bypasses model planning and evidence selection and is not a provider-backed research run. Two new isolated frontend submissions (`b53d33d3-cad4-4f43-8943-3fc5969367c0`, `abcac2c5-5cb7-4f52-b9bb-116f5cb40d0f`) failed before search with sanitized `provider_server` diagnostics in planning. Each retained zero sources; browser console errors and warnings were zero. The fresh source join is verified offline; live technical acceptance remains open pending a provider call that reaches research execution. The normal `.research-jobs.sqlite3` database was left untouched after removing the single accidental test row created by an earlier non-isolated attempt.
