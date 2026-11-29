# Claim-based synthesis

Evidence evaluation selects bounded passage IDs from retrieved text. The backend resolves them to exact source sentences before assigning evidence status. Older exact-excerpt responses remain readable and are rechecked against retained source text. A user-provided public document enters the normal retrieval queue ahead of search candidates and uses the same access policy and fetch budget.

After evaluation, FieldNote keeps a run-local packet of up to six verified or corroborated claims with direct support. Each claim can carry two exact passages with a source ID, title, URL and an optional page locator. The backend matches both the source ID and URL, confirms each excerpt is present verbatim, and excludes instruction-like content and conflicting, weak or unknown findings. The packet includes known evidence limitations.

Ollama and Gemini receive the same compact projection of the question and claim IDs with approved wording. The response object has two fields, `answer` and `claim_ids`. Each answer line must match the approved claim in the corresponding position. The validator permits formatting differences in whitespace, a list prefix and a terminal period. This conservative rule keeps unsupported factual additions out of the answer. The backend renders the approved claims and assigns clickable citations from the packet. Both the model and deterministic modes retain structured citation records containing exact excerpts.

Either provider may wrap the JSON object in a Markdown fence. Malformed JSON or an invalid object shape can trigger one repair call while the run has time. Unknown IDs, incompatible prose, a provider timeout and truncated output go straight to deterministic evidence synthesis. The diagnostic remains available with the run. If evidence supports the answer and the run has no recorded coverage gap or retrieval failure, the fallback can be completed. Retrieval failures, unresolved evidence, or an answer that omits approved claims produce a partial result. An empty packet produces an explicit limitation. The run is failed if it retained no useful source material. Stored model diagnostics retain provider metadata and omit raw completion text, including text in historical job records.

Claim selection and exact citation checks verify grounding in retained content. They do not establish source truth or exhaustive coverage. Keep evaluating question relevance, source quality, contradictions and whether the retained statements answer the whole question.

## Live checks on 2026-11-29

Isolated runs used the configured Tavily adapter and SQLite research service. Citation checks resolved reported URLs and exact excerpts against actually retained source text. The document-scoped NIST run set a one-document fetch budget and prioritized the linked [NIST publication](https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-145.pdf). The usual saved provider and research settings were preserved.

| Provider and scenario | Job | Seconds | Status and mode | Claims / citations | Diagnostic and limitation |
| --- | --- | ---: | --- | --- | --- |
| Ollama `llama3.2:3b`, What is RAM? | `d8ff7496-3cfe-4501-897a-2ea72c38cde6` | 32.45 | Partial, deterministic evidence | 1 / 1, resolved | Unreferenced prose and one robots-policy failure |
| Ollama `llama3.2:3b`, SQLite versus PostgreSQL | `c0e29777-4ba3-4aff-afa2-ceef5b5493ff` | 11.57 | Partial, deterministic evidence | 1 / 1, resolved | Unreferenced prose and one HTTP 403 |
| Ollama `llama3.2:3b`, NIST SP 800-145 definition | `457bfb35-0d5d-4f85-be02-a19d43506531` | 13.86 | Completed, deterministic evidence | 1 / 1, resolved on PDF page 6 | Unreferenced prose triggered fallback |
| Gemini `gemini-3.1-flash-lite`, What is RAM? | `bc56ff1c-bd73-4d3d-9c58-f7e8290940dc` | 70.63 | Partial, deterministic evidence | 4 / 4, resolved | Synthesis timeout and two HTTP retrieval failures |

An earlier Gemini RAM run used the same synthesis contract with the previous evidence evaluator. It returned two model-selected claims and two resolving citations. The answer stayed partial because the evidence report had unresolved items and the model left out one approved claim. Job `8d96fd5b-8c46-45e1-9121-cdc81f60e314` took 41.44 seconds.

The NIST PDF scenario was repeated in job `d0927ebe-20ae-4810-b6ed-c61cf1a5730a`. It completed in 12.36 seconds with deterministic evidence synthesis, one claim, and one resolving citation to PDF page 6. The retained passage was checked for the actual definition. The synthesis diagnostic was `unreferenced_prose`.
