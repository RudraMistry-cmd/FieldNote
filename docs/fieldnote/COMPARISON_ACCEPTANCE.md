# Comparison evidence acceptance

Frozen before editing the attribution logic. Each listed criterion must be evaluated for both subjects.

| Case | Prompt |
| --- | --- |
| Prior holdout | Compare Python list and tuple for mutability and item access. Use https://docs.python.org/3/library/stdtypes.html |
| File formats | Compare PNG and JPEG for compression and transparency. |
| Network address formats | Compare IPv4 and IPv6 for address length and address notation. |
| Stylesheet layout | Compare CSS Grid and Flexbox for dimensions and item placement. |
| Reversed paraphrase | Compare tuple and Python list regarding item access and mutability. |
| Reversed paraphrase | Compare JPEG and PNG in terms of transparency and compression. |

Live checks submit through the normal research workspace with isolated storage and external search. Deterministic checks additionally require rejection of swapped predicates, unsupported mentions, heading-only evidence, wrong versions and ambiguous flattened tables. A resolving citation by itself does not establish adequate coverage.

## Observed results

The first six runs used `4935baf`, Google `gemini-3.5-flash-lite`, Tavily, a 125-second deadline, four initial search slots, one follow-up slot and zero retries. Raw browser reports, extraction inputs and selected IDs, assessments and reasons, synthesis packets, exact citations, and the offline coverage recheck are retained in `%TEMP%/fieldnote-comparison-batch`. The audit database is isolated. No cloud credential was recorded in these artifacts. All six browser runs recorded zero console errors and zero failed browser requests.

| Case | Job and duration | Sources, citations and outcome |
| --- | --- | --- |
| Prior holdout | `7fa5c193-3d4b-48ff-b1d6-0d429a010086`, 42.58 s | Six sources and three citations. Partial after two server-side retrieval failures. Deterministic synthesis preserved all four facets after `omitted_verified_facet_evidence`. Citation 1 supports lists' mutability and tuples' immutability, citation 2 corroborates list mutability from the official reference, and citation 3 supports indexing and slicing for both. |
| File formats | `70ea686f-a1f4-4d00-9bd6-1a92cacfe081`, 1.70 s | Failed at `invalid_plan` before search. Zero sources and citations. |
| Address formats | `7b566574-43ed-4451-b3fa-0cd32c8faccf`, 29.23 s | Six sources and one deterministic citation after `provider_server` during synthesis. IPv6 had zero eligible candidates. Both provisional IPv4 facets pointed to a flattened table with missing column labels. The final attribution guard excluded that citation when coverage was rechecked. All four facets remain unresolved in the recheck. |
| Stylesheet layout | `85e223ce-1668-4602-a123-e624a11500a0`, 30.80 s | Seven sources and one model citation after an `invalid_schema` repair. The only cited passage was about the cost of a property rather than the requested layout difference. The guarded recheck counted zero facets. |
| Reversed list/tuple | `4f3798c2-7c38-4408-a196-e0d5abeec08d`, 53.75 s | Four sources and two model citations. Partial after four retrieval failures. Citation 1 covers indexing and slicing for both subjects. Citation 2 distinguishes their mutability. All four facets remained supported in the guarded recheck. |
| Reversed image formats | `5f368e46-8f49-45b8-870b-05ee3888c88e`, 30.81 s | Seven sources and four deterministic citations after `omitted_verified_facet_evidence`. The selector supplied no JPEG claim from three transparency and two compression candidates. The provisional PNG compression citation referred to conversion from another format and was excluded by the final guard. Three exact citations still cover PNG transparency. |

The root cause of the original holdout was both subject attribution and inconsistent tokenization. The generic stop words treated singular “list” as an instruction, whereas plural “lists” could become a subject token after filtering. Subject matching now handles singular and plural names independently of criterion stop words. The Python qualifier can be inherited from the reference title and separate local predicates can support two subjects in the same exact citation. The guards also exclude speculative or documentary mentions, table columns without attribution, and unqualified claims in conversion articles. Existing narrowed criterion rules were retained. This remains a conservative parser for explicit constructions, with ambiguous clauses left unresolved.

The guarded recheck reused exact citations from stored runs to measure whether the new predicate accepts them. It did not represent new model extraction, retrieval, synthesis, or job states.

The guarded revision `543c061` was also tested in a fresh browser submission of the original holdout using the same model and budgets. Job `c643574a-4bbc-4c30-b6f4-4a76408fa526` took 49.42 s. It produced a partial model answer with six sources and three citations and reported two retrieval failures. All four facets had substantive support. Official reference citations 1 and 2 establish list mutability and tuple immutability respectively. Citation 3 supports indexing and slicing for both types. No synthesis diagnostic or unmatched citation was recorded. The citation details opened from the keyboard at 1440 × 900 and 390 × 844, with no page overflow, console errors, or failed browser requests.

The final full backend suite passed 317 tests. Focused comparison, coverage, and evidence checks passed 39. The frontend production build and Git whitespace checks passed. Local inference was deferred. General comparison acceptance remains open for missing candidates, malformed plans, and model omissions as recorded above.

## Candidate recall correction

Revision after `d19bf8d` separates passage candidacy from final support. A subject-anchored passage can be offered to the evidence selector even if its wording does not yet satisfy a material facet. Facet IDs in that input remain conservative support hints; an extractive selection is accepted only after the final `passage_relevant` attribution check. This retains exact source text and the existing 28-passage bound. Deterministic regressions cover a paraphrased predicate, topical mentions, and unresolved documentation language. The malformed-plan recovery at `d19bf8d` keeps both comparison subjects and all dimensions in its single bounded search query.

The previous live run artifacts were not present in the current temporary directory, and no fresh cloud frontend run was made for this correction. Therefore the stage at which IPv6, Grid/Flexbox, and PNG/JPEG evidence was lost in those runs is still unverified, as is whether the higher-recall candidate input improves live answers. No release acceptance is inferred from the passing tests. A bounded follow-up for unsupported facets remains open; the current adaptive search path triggers on search and retrieval gaps rather than assessed facet gaps.
