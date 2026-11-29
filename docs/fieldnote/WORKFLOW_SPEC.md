# Specialized workflows (Phase 8)

Workflow templates cover competitive intelligence, technical teardown, product comparison, regulatory/policy brief, historical reconstruction, and investigative analysis. Each run snapshots its objective, scope, source policy, evidence criteria, stopping criteria, budget, and template version. The lead coordinator owns the final decision and may choose a single-agent path for simple questions.

Complex runs receive a bounded task plan. Tasks are persisted with dependencies, attempts, role, budget, and reason for delegation. A workflow plan is not evidence: only the existing research engine and evidence graph can promote source-backed claims.

## Execution and recovery

Start enqueues a durable research job for the first eligible task. The existing research worker advances active workflows independently of browser polling. Delegation is opt-in. Each child uses the configured model and search providers, with its allocation capping initial searches and page fetches. The source types supplied in scope are planning preferences. The existing research engine still applies its retrieval policy and timeouts.

Partial prerequisites can allow independent checks to continue with a recorded limitation. Failed or cancelled prerequisites block dependent work. A task has one stable child-job identity across retries and process restarts. Interrupted running jobs follow the research store's recovery policy, and graph indexing can resume for a terminal child whose evidence was saved before the interruption. Cancellation stops pending work and preserves evidence from tasks that had already finished.

The detail and action routes require the matching `project_id` query parameter for project-scoped workflows. Project deletion removes the workflow, its task records, and its workflow-owned jobs. Evidence edges expose the original research job, workflow, task, role, project, URL, and exact excerpt. Diagnostic codes and stages distinguish provider, execution, storage, graph, and recovery failures. Local exception logs retain stack locations and exception types without serializing exception messages or prompts.

## Local verification on 2026-11-29

A visible Chrome session used an isolated SQLite database, Ollama `llama3.2:3b`, and the existing Vite proxy. Job durations below run from creation to terminal state and include queue time. Each row ended in `partial` with `invalid_schema` at synthesis. Retrieval finished and retained two sources for each job.

| Scenario or task | Research job ID | Seconds | Sources | Verified assessments | Answer citations | Bounded repair result |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Project conversation on synchronous and asynchronous SQLite WAL checkpoints | `49a7ea77-8d81-40b8-9bf1-e1693bd1a46a` | 41.78 | 2 | 0 | 0 | Unsupported excerpt |
| Single lead workflow asking what SQLite WAL is | `236227a8-4c2c-596f-98c2-2bb04b1a4978` | 78.11 | 2 | 0 | 0 | Unsupported excerpt |
| Delegated comparison of WAL and rollback journals, lead | `3c85341d-b587-5c52-b256-bd581a2fcfa5` | 110.45 | 2 | 0 | 0 | Invalid schema |
| Delegated comparison, independent search | `7100f7c9-0441-5363-bafc-d62dd849a8d6` | 34.38 | 2 | 0 | 0 | Invalid schema |
| Delegated comparison, verifier | `15ff0cc7-3264-5542-b91e-06017c4790ed` | 14.73 | 2 | 1 | 1 | Unverified marker, followed by a cited deterministic summary |

The simple workflow was `77d20d3d-3069-4d1c-a311-d434d3e8eff5`. The delegated workflow was `9cbc9910-f75a-4546-aa84-fdc375d40678`. Its verifier passage resolves to claim `a3826001-0714-4e4f-a924-79ff0c38a109` and matches the stored source text and fallback citation. The live browser console was clean. These runs demonstrate execution and evidence preservation. They do not establish reliable model synthesis for this Ollama model.
