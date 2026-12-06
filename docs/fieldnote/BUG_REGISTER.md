# FieldNote release bug register

See the [baseline audit](FINAL_AUDIT_REPORT.md) and [remediation results](REMEDIATION_VERIFICATION.md) for the applicable revisions.

| ID | Classification | Severity and impact | Status | Disposition |
| --- | --- | --- | --- | --- |
| FN-01 | Research quality | High. A valid citation may support only a small part of the answer. | Open. On `2e3cc47`, fresh technical and PDF jobs both returned partial with one material facet unanswered; the PDF checkpoint text was retained but not selected | Fix before release |
| FN-02 | Search provider limitation | High. Ordinary keyword questions may yield no source under the keyless default. | Open, release-blocking | Fix before release |
| FN-03 | Link-following quality | High. Low-value navigation can consume the fetch budget and obscure primary evidence. | Structural filtering and ranking added. Some low-value links remain in real traces | Fix before release |
| FN-04 | Project isolation and analysis lookup | High. Project evidence could be opened without its project scope. | Resolved in `4e1c413` | Fix before release |
| FN-05 | Research status | High. A single verified claim could label multi-part work complete. | Completion uses material facets in `8808c69`. The heading-only PDF false completion was corrected in `ee2e738` and checked against retained live evidence | Fix before release |
| FN-06 | Analysis replay | High. A revised claim can change a replay without changing the input checksum. | Resolved in `c746de4` for new snapshot-backed analyses. Legacy recipes report unavailable inputs | Fix before release |
| FN-07 | Monitoring coverage | Medium. Relevant changes beyond retained excerpts or requiring semantic comparison can be missed. | Open | Defer with explicit limitation |
| FN-08 | Accessibility | Medium. The light-theme sidebar connectivity text is difficult to read. | Open | Fix before wider sharing |
| FN-09 | Hosted operations | High. Authentication and recovery passed locally. Hosted routing and load remain unverified. | Blocked on infrastructure, release-blocking for sharing | Fix before wider sharing |
| FN-10 | Conversation and project UX | Medium. Cross-workspace ownership is isolated, but project conversations appear in the same seat's global list. | Open | Fix before wider sharing |
| FN-11 | Retention and purge | High for public use. Historical job input snapshots and backups can outlive memory deletion. | Open, release-blocking for public use | Fix before release |
| FN-12 | Document/source availability | Medium. The first selected NIST publication PDF returned HTTP 404. | Audited as a source failure | Defer with explicit limitation |
| FN-13 | Live and manual verification | High. Deployed scenarios, the topic-change briefing and the user's acceptance still need evidence. | Three isolated frontend scenarios were run on `2e3cc47`, all partial; deployed and other release checks remain unverified | Fix before release |
| FN-14 | Search and retrieval budget | High. A slow search provider can consume the budget before an explicitly supplied source is fetched. | Search-before-fetch starvation corrected in `9567279`. Upstream deadline behavior remains transport-dependent | Fix before release |
| FN-15 | Unsupported analysis capability claims | Medium. Evidence collection could be mistaken for hypothesis evaluation or statistical analysis. | Operation labeling corrected in `c746de4`. Statistical evaluation remains unsupported | Defer with explicit limitation |
| FN-16 | Comparison evidence and answer attribution | High. Requested dimensions remain unanswered and a quoted mixed passage can be presented as a verified finding under the wrong dimension. | Open. Post-fix job `1a9a254d-ebd1-4055-b512-5c3ab95317a5` still cited two ambiguously flattened comparison rows for SQLite writes; SQLite overhead remained unanswered. The former mixed passage was not fetched in this run | Fix before release |
| FN-17 | Comparison facet and conversation title presentation | Medium. A trailing coverage instruction became a facet; the full first prompt became an oversized heading. | Exact facet labels verified in fresh frontend job `bc33ab18-a5f1-4bb3-afb0-d2c1cbd980ce`; conversation heading verified in a separate mocked desktop/mobile check | Keep broader phrasing and title cases under review |
| FN-18 | Research-history API proxy | Medium. After a fresh visit, server history could disappear from the frontend. | Resolved locally and rechecked in all three fresh frontend runs on `2e3cc47`; each job reappeared from server history on a new visit | Keep regression test |

## FN-01 — incomplete answers with grounded excerpts

Submit the technical and comparative questions in the audit report with Ollama `llama3.2:3b`. Expect actual task behavior for both Python mechanisms, and both databases evaluated on the same criteria. At `4e1c413`, the Python answer stated native support. The comparison cited a 2015 SQLite website traffic example. Neither answered its full question. Source and excerpt resolution succeeded. The model-selection diagnostics were `unreferenced_prose` and `unknown_claim_id`; fallback retained exactly the accepted evidence. `evidence.py` ranks and caps candidate passages, and `synthesis.py` can only choose from the resulting packet. The relative contribution of passage ranking, search coverage, and model selection is unmeasured. Add explicit tests for facet coverage, require a checked limitation for each unanswered facet, and add realistic comparison fixtures with uneven evidence. Keep citation validation.

In the remediation, the technical run found a passage about `asyncio.to_thread` while the task facet remained unanswered. One of four comparative facets had support. The accessible PDF yielded a physical locator but no substantive answer. The live research quality gate remains open.

The follow-up at `a005cb6` records each earlier loss separately. The latest cloud runs covered the two technical facets, four database facets and both PDF facets, including the physical page. The holdout comparison left both “Python list” facets unanswered despite retrieved passages about both subjects. It exposed asymmetric topic-qualifier matching during passage selection and an unselected supporting candidate during extraction. The actual citations and side-by-side failure traces are in [remediation verification](REMEDIATION_VERIFICATION.md). The saved Gemini model failed before retrieval with HTTP 503. The isolated run used another Gemini model. Local-first verification was deferred at the user's request.

The [comparison attribution audit](COMPARISON_ACCEPTANCE.md) verified all four facets for the list and tuple holdout, including reversed subject order. The broader set still found malformed planning, missing relevant candidates, and selection omissions. The guarded revision excludes the unsupported table and conversion citations identified in those runs. FN-01 remains open.

## FN-02 — keyless default lacks sufficient discovery

With the keyless DuckDuckGo adapter, submit “Infinix GT 30 Pro specifications”, then “How much watt charging does it support?” Expect an eligible source or a clear failure. Both runs kept the exact device and returned no usable source. The follow-up issued queries including “Infinix GT 30 Pro watt charging”. No evidence was available to validate a charging number. `backend/app/search/providers` implements the available adapters and the default is the Instant Answer path. Validate an authorized search configuration with query-level coverage on several product and technical questions. Keep keyless failure explicit and add an empty-provider regression if a new fallback is introduced.

## FN-03 — irrelevant followed links

Give the Python task documentation and context-variable documentation URLs in the technical question. Expect a relevant original reference and a cited passage from it. The observed chain visited the Python homepage, the foundation page, and unrelated library pages. `web/extract.py` scans page anchors in document order. `execution.py` takes the first four links per retained page and stores parent provenance. Add relevance and navigation filtering, then regress with a page containing navigation links ahead of an original study or release note. Verify the deeper passage is actually used.

## FN-04 and FN-05 — resolved during the audit

- **FN-04.** With an existing project claim, call the graph detail URL without a project ID. The original endpoint returned 200 and exposed that claim within the current seat's global scope. Project analysis also failed to reopen because its lookup searched only global records. `4e1c413` validates graph scope, filters lineage, and looks up analysis by ID and scope. The regression tests check global, wrong-project, and correct-project requests. The workflow integration fixture now includes the required project scope.
- **FN-05.** In the technical and comparative baseline, a single citation-backed claim produced a completed status on work with several planned facets. `3abf37d` reports partial when a multi-task plan retains only one verified claim. The regression preserves citations and verifies the explicit limitation. Full task-by-task coverage still needs FN-01.

## FN-06 — replay can use newer versions of the inputs

Create an analysis from a verified claim. Update the evidence status for the same claim, then replay the analysis. The expected behavior is to use the original claim revision or report revised inputs. A temporary SQLite probe reproduced changed result values after revision 1 became revision 2 while the checksum stayed the same. `services/analysis.py` hashes claim IDs and parameters, while replay reads current claims. Store immutable input revision IDs and digests. Regress replay after a claim update and after backup restoration.

## FN-07 — bounded monitor snapshots

Activate a selected-source monitor, establish a baseline, then make a change after its first 60 retained passages. The code compares that bounded excerpt sample. A change outside the sample is invisible. A different search result set can also change a topic snapshot even when the underlying subject has not changed. No semantic materiality analysis or second investigation runs after a source change. Add controlled change/noise fixtures and label coverage before expanding unattended follow-up.

## FN-08 — low-contrast sidebar status

Switch to the light theme, open the expanded sidebar, and inspect “API connected” on the dark forest rail. The renderer uses the light-theme success color `#236347` on `#1d3529`. Measure the palette in the affected component, then use a contrast-appropriate status token for the rail and test connected, offline, and warning states. The main surface and theme direction remain consistent with FieldNote.

## FN-09 — deployment and capacity validation

Use two test seats against deployed HTTPS on the Oracle VM from the actual Vercel frontend. Expect preflight, credentials, isolation, restart, restored citations, and bounded service behavior. The local tests cover the backend contracts and the frontend build. The audit environment had no deployed test endpoint or configured operator credentials. Validate Caddy and the systemd unit on the target OS. Run a multi-seat load and recovery drill before sharing.

## FN-10 — same-seat conversation navigation

Start a conversation from a project and open the global Conversations list. The workspace list is populated without a project predicate in `services/conversations.py`, so the project conversation is visible alongside unscoped conversations. This is within one authenticated seat. Project memories still require project scope. Provide scoped lists and direct project conversation navigation, then test that global discovery and scoped continuation behave as intended.

## FN-11 — historical copies after memory deletion

Use a corrected summary or project memory in a research job, then delete the original. The old job input and earlier backups can retain copies for historical traceability. `ConversationService` stores the assembled context in the research request. The operator guide documents retention and private backup expiry, which still require operator action. Define a user-facing scrub/export contract for released public accounts and test all affected records, artifacts, and restoration.

## FN-12 and FN-13 — remaining acceptance

- **FN-12.** Submit the NIST PDF URL recorded in the audit. At `4e1c413` it returned HTTP 404, with an explicit retrieval failure and zero citations. An alternate accessible W3C PDF supplied a page-bearing case. The separate Python unavailable-source scenario retained four citations alongside a live HTTP 404. Keep both as regression probes.
- **FN-13.** The audit exercised a live delegated workflow and upgrade from a seeded pre-Phase 9 database. A live topic-change briefing, migration of reviewed real-world data, deployed reliability, comprehensive assistive-tech testing, and independent user acceptance have no recorded results. Use [the manual guide](MANUAL_UAT_GUIDE.md) and record exact evidence for each tested path.

## FN-14 — search can starve an explicit source

Submit the NIST document question with the default search budget while the search provider is slow. The app should attempt the supplied document within the research budget. At `3abf37d` the run spent about 167.55 seconds on eight timed-out searches and then finished without attempting the explicit URL. `collect_research` builds the direct-source batch but executes search before its first fetch loop. Prioritize guarded direct retrieval and reserve time for evidence evaluation. Add a deterministic slow-search regression with a successful direct fetch and preserve the independent HTTP-404 case.

## FN-15 — evidence is not a hypothesis test

Create a hypothesis operation with one retained claim. Previously `services/analysis.py` marked it testable solely because that selection was nonempty. The expected status is unassessed until an actual testability evaluation occurs. The corrected result records the evidence count and `not_evaluated`, and explains that no test was performed. Comparison and dated-observation operations describe their calculation limits. Retain the regression with a real selected claim. New statistical functionality is outside this correction.

## FN-16 — comparison passage selection and semantic coverage

Fresh browser jobs on `bce2994` are recorded in [comparison acceptance](COMPARISON_ACCEPTANCE.md). PNG/JPEG answered four requested facets from one source, but IPv4/IPv6 returned no claims despite a retained page with a direct four-facet sentence. Bounded candidate ranking omitted that sentence. Grid/Flexbox accepted only Flexbox passages, and a placement passage ending in a “Dimensions” heading was incorrectly counted for the dimensions facet. The Python list/tuple holdout answered mutability but omitted item access. A bounded generic ranking tweak failed a live recheck and was reverted. Keep this release blocker open until passage selection and semantic facet support are verified on fresh held-out questions, with wrong attribution and misleading headings rejected.

A later bounded semantic verifier trial rejected unknown support edges and adjacent headings. Fresh browser rechecks supported the two list/tuple mutability facets and one Grid placement facet without the earlier misleading dimensions count. Item access, the remaining Grid/Flexbox facets, and IPv4/IPv6 remain unanswered. The configured cloud provider also returned server and network failures during several fresh runs. Keep FN-16 open; the new verifier is a partial safety improvement, not evidence of complete comparison behavior.

The offline stage trace in the acceptance report localizes the baseline IPv4/IPv6 loss to candidate ranking and the list/tuple item-access loss to selection or final relevance validation; the raw model selection response was not retained, so the latter cannot be narrowed further. Add sanitized candidate/selection/rejection trace fields before claiming that a future fix resolves these losses. The facet verifier now reserves synthesis time and skips its model call when the research deadline is nearly exhausted.

A later offline correction ranked subject-attributed predicates above short headings and allowed a directly quoted comparison passage with alternate wording to reach the bounded facet verifier. The answer packet now excludes comparison claims lacking validated facet support. Minimal fixtures built from actual observed sentences and URLs pass, including a normal-run positive and a no-support limitation. This is not a live full-page recheck; keep FN-16 open until fresh provider runs establish that the missing predicates are selected, verified and cited without wrong-subject or heading false positives.

One bounded evidence-driven follow-up checkpoint now searches for unanswered material facets within the existing query, fetch and deadline limits. Offline tests cover deduplication, subject/version rejection, provider failure, deadline and preservation of earlier evidence. Its real-world yield and the risk of spending the reserved slot on a lexical paraphrase remain unmeasured because no fresh provider call was made in this correction. Keep FN-16 open.

An isolated API comparison job `9c427955-f184-48c5-bd74-e076245f2fe6` retained six sources and three evidence packet claims, but Google facet verification returned `facet_provider_server`. All four SQLite/PostgreSQL facets remained unanswered and no citation was emitted. The opt-in trace linked selected passages across both evaluation passes to packet claims, then showed all three rejected at verification. This validates trace visibility and fail-closed behavior for this provider failure; it does not resolve FN-16 or substitute for frontend acceptance. See [release handoff](RELEASE_HANDOFF.md).

The verifier previously returned immediately on provider/JSON/truncation errors, before its conservative direct-passage fallback. The corrected path runs that same strict fallback on those failures and preserves the error, leaving the job partial. Offline tests support only directly attributable concurrent-write claims in the database fixture and reject overhead inferred from serialization behavior. No live rerun of the failing job has been made; FN-16 remains open.

## FN-17 — trailing scope instruction and oversized conversation heading

The isolated SQLite/PostgreSQL prompt appended “Address both databases for both criteria.” The old comparison parser included that sentence in the operational-overhead facet label and could pass it to a follow-up query. The corrected parser strips only a separate trailing `address`/`cover` coverage clause with explicit scope quantifiers, preserving the two real dimensions and the original research question. The first-message auto-title now uses a normalized first clause capped at 64 characters; full message and job question stay unchanged and searchable. Explicit rename and project-supplied titles remain intact. Tests cover the observed prompt, punctuation and subject-order variants, substantive “both criteria” wording, long titles and whitespace. A subsequent mocked browser check found that this title still occupied four oversized lines. The long-title heading now uses a smaller responsive type scale without clipping the text; ordinary short titles retain the original scale. With the generated ellipsis title, the heading occupied two lines at 1440×900 and 390×844 (76px and 48px respectively). The complete original question remained visible in the message, neither viewport had horizontal overflow, and there were no console errors. Two fixture requests were aborted during navigation; no backend or model was called. Live research and other imperative phrasing outside the narrow parser rule remain unverified.

FN-16 update, 2026-12-06: The observed flattened SQLite/PostgreSQL table rows are now rejected by a conservative structural guard in deterministic tests; it cannot recover lost column ownership and is not a general table parser. A fresh frontend comparison job `1e7e4923-c370-43bd-9615-ba5140bfc7c0` returned partial with only SQLite write and overhead facets supported; both PostgreSQL facets were unanswered and three fetches failed. The ambiguous rows were not retrieved, so their rejection is not yet live-proven. FN-16 remains open. Separately, PDF job `f26c83ab-c832-4e14-a2e2-8bd07fd35e2a` now cited substantive checkpoint 9.1 and 9.4 requirements from physical page 18, but remained partial after one fetch failure and gave only a narrow Guideline 9 rationale. See [comparison acceptance](COMPARISON_ACCEPTANCE.md) for citations, prompts and limits. The technical question's second facet also remains open.
