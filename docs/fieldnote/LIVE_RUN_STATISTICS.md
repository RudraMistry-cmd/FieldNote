# FieldNote live-run statistics ledger

Updated 2026-12-09. This is a hand-collected acceptance sample, not a representative benchmark or an overall success-rate denominator. Counts below include only the listed current-code frontend runs. `completed` means the research job reached the product's completed state; a partial run with all displayed facets supported is still reported separately as partial. Durations are elapsed job-record time from creation to terminal update, not user-perceived latency guarantees.

## Completed end-to-end runs

| Job ID | Created (UTC) | Scenario | Outcome | Evidence and retrieval metadata | Notes |
|---|---|---|---|---|---|
| `e15057b2-c3c7-4fb8-90b1-2b7ea334041f` | 2026-12-09 13:19:35 | Direct-source NIST SP 800-145 PDF: definition, five characteristics, physical page | **completed**, 9.08 s | 3/3 coverage facets supported; 6 citations; all cite `nvlpubs.nist.gov` PDF page 6; 0 searches; 1 fetch, fetched successfully | User supplied the official PDF URL. Model synthesis mode. |
| `ea06dfdc-f399-4d7a-9922-f4f6d3d3944c` | 2026-12-09 13:30:58 | SQLite vs PostgreSQL concurrent writes and small-team operational overhead | **completed**, 37.81 s | 4/4 coverage facets supported; 6 citations across `sqlite.org` and `postgresql.org`; 8 searches; 5/5 fetches succeeded | Synthesis omitted verified facet evidence, so deterministic verified-evidence output was used. The app still completed because coverage and citations passed. One retained secondary source was not cited. |

## Substantive answers that remained partial

| Job ID | Created (UTC) | Scenario | Outcome | Evidence and retrieval metadata | Why partial |
|---|---|---|---|---|---|
| `0305d751-baf2-41e0-9890-d82111376286` | 2026-12-09 13:29:39 | `asyncio.create_task`, `asyncio.to_thread`, and worker-thread `ContextVar` changes | **partial**, 35.52 s | 3/3 facets supported; 5 citations to `docs.python.org`; 6 searches; 8 fetch attempts, 6 fetched and 2 failed | Google planner `provider_server`; synthesis diagnostic `unreferenced_prose`; deterministic evidence synthesis used. |
| `b46d80a3-df6a-4472-8fa9-9c49182ea6a4` | 2026-12-09 13:44:51 | Unscoped NIST SP 800-145: definition, five characteristics, physical page | **partial**, 31.40 s | 3/3 facets supported; 6 citations to official `nvlpubs.nist.gov` PDF page 6; 6 searches; 7 fetch attempts, 5 fetched and 2 rejected as subject mismatches | Google planner `provider_server`; model synthesis diagnostic `provider_malformed_response`; deterministic evidence synthesis used. The browser showed the answer and partial-status banner; browser console errors/warnings: 0. Layout overflow was not measured for this run. |

## Cohort metadata and interpretation

- All four jobs were submitted through the isolated local FieldNote frontend (`127.0.0.1:5195`) to the current-code backend (`127.0.0.1:8025`) using an isolated SQLite audit database. User-owned services on ports 5173 and 8000 were not used or changed.
- Runs used the configured Google provider; no Ollama inference was used. Exact model IDs and provider latency are not part of this small ledger.
- Backend test suite at this revision: 464 passed. Frontend production build passed. These checks are separate from the four live-run outcomes.
- The two completed rows and two substantive partial rows are intentionally separated. Do not describe all four as successful, calculate a product-wide completion rate from them, or treat these selected acceptance cases as statistically representative.
- Evidence quality was checked by facet state, citation URL, and page locator as recorded. The ledger does not claim independent corroboration where sources are one publication or primary documents.
- Credentials, access keys, private model settings, and raw prompts/model payloads are not stored here. Job IDs refer to the isolated local audit database; that ignored database is not a deployment artifact.
