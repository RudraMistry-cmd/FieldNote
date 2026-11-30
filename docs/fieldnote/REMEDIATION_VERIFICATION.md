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
