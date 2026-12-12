# Web Research Agent

Fieldnote is a local-first research workspace. This repository contains a
FastAPI backend with validated domain models and settings, a provider-independent
search layer with DuckDuckGo, Tavily, optional SearXNG and automatic fallback, public
HTML retrieval and text extraction, an in-memory research corpus, local and
cloud model adapters, research planning, bounded adaptive follow-up searches,
and a frontend connected to the research execution API. Evidence evaluation,
grounded answer synthesis, and PDF extraction are included in the current
foundation.

## Prerequisites

- Python 3.11 or newer
- Node.js 20.19+ (20.x) or 22.12+ (22.x and newer)
- npm (included with Node.js)

No Docker, external database, or paid infrastructure is required. DuckDuckGo
search requires no key; Tavily is optional and requires a Tavily API key.
SearXNG is an optional self-hosted metasearch service and requires Docker.
Automatic fallback tries configured Tavily, configured SearXNG, then DuckDuckGo;
queries are sent to each provider in that order until one returns results.
Research jobs are stored in a local SQLite database using WAL mode. The
default file is `.research-jobs.sqlite3` (ignored by Git); override it with
`WRA_RESEARCH_DATABASE_PATH` when needed.

The research composer accepts public links, text files, text PDFs and supported
images within strict size limits. Image text is model-derived and labeled as
OCR; it is not treated as directly verified evidence. Attached files are kept
in the local job record to support queued-job recovery. Use local model routing
for sensitive documents, and review [retention and disclosure boundaries](docs/fieldnote/SECURITY_AND_PRIVACY.md)
before using cloud models or hosted deployment.

## Project Structure

```
.
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── routes/
│   │   │       ├── model_settings.py
│   │   │       └── research.py
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── config.py
│   │   │   └── model_preferences.py
│   │   ├── llm/
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   └── chat.py
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── findings.py
│   │   │   ├── research.py
│   │   │   └── source.py
│   │   ├── search/
│   │   │   ├── base.py
│   │   │   ├── registry.py
│   │   │   └── providers/
│   │   │       ├── first_provider.py
│   │   │       └── tavily.py
│   │   ├── services/
│   │   │   └── research_jobs.py
│   │   ├── web/
│   │   │   ├── __init__.py
│   │   │   ├── extract.py
│   │   │   └── fetch.py
│   │   ├── __init__.py
│   │   ├── corpus.py
│   │   ├── execution.py
│   │   ├── main.py
│   │   └── planning.py
│   ├── tests/
│   │   ├── search/
│   │   │   ├── test_first_provider.py
│   │   │   ├── test_search_contract.py
│   │   │   └── test_tavily.py
│   │   ├── test_corpus.py
│   │   ├── test_execution.py
│   │   ├── test_health.py
│   │   ├── test_llm.py
│   │   ├── test_model_settings_api.py
│   │   ├── test_models.py
│   │   ├── test_planning.py
│   │   ├── test_research_api.py
│   │   ├── test_research_jobs.py
│   │   └── test_web_fetch.py
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── App.tsx
│   │   ├── ModelSettings.tsx
│   │   ├── index.css
│   │   └── main.tsx
│   ├── index.html
│   ├── package.json
│   ├── tsconfig.json
│   └── vite.config.ts
├── .env.example
├── .gitignore
└── README.md
```

## Backend Setup

Open a terminal and run these commands from the repository root:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

On macOS or Linux, activate the virtual environment with:

```bash
source .venv/bin/activate
```

If PowerShell blocks the activation script, allow it for the current terminal
session and run the activation command again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

## Run the Backend

With the backend virtual environment active, from the `backend` directory:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

The API is available at <http://127.0.0.1:8000>. Verify the health endpoint:

```powershell
curl.exe http://127.0.0.1:8000/health
```

Expected response:

```json
{"status": "ok"}
```

Interactive API documentation is available at <http://127.0.0.1:8000/docs>.

## Optional SearXNG search

Copy `.env.example` to `.env`, replace `SEARXNG_SECRET` with a unique random
value, and start the optional service from the repository root:

```powershell
docker compose up -d searxng
```

It listens only on `127.0.0.1:8080`. In local Model Settings, choose
**Self-hosted SearXNG** and keep that base URL, or choose **Automatic fallback**
to try configured providers in sequence. Do not expose the service publicly.
The app continues to work without Docker by using DuckDuckGo or configured
Tavily search.

## Run Backend Tests

With the backend virtual environment active, from the `backend` directory:

```powershell
pytest
```

The test suite covers the health endpoint, domain models, settings, research
jobs, search providers, and webpage retrieval and extraction. It uses mocked
HTTP transports and requires no network access or live credentials.

## Frontend Setup

Open a second terminal and run these commands from the repository root:

```powershell
cd frontend
npm install
```

## Run the Frontend

From the `frontend` directory:

```powershell
npm run dev
```

Start the backend first, then open <http://localhost:5173> in a browser.
Vite forwards `/api/health`, `/api/research`, and `/api/settings/model` requests to the FastAPI
server at `http://127.0.0.1:8000`. Set `RESEARCH_API_TARGET` in the frontend
server's environment if the backend uses a different address.

Fieldnote submits questions with `POST /research` and reads job status and
results with `GET /research/{job_id}`. Submission returns a queued job ID
while the backend runs the research. Fieldnote polls while the job is queued
or running. Select a research model in Fieldnote Settings before submitting.
Submitted questions and job IDs are saved in the current browser. Jobs are
persisted in the backend SQLite database, so restarting the backend keeps job
history, progress, results and failure explanations. A local coordinator drains
durable queued work when the backend starts; interrupted running work becomes
an explicit failed or partial result rather than silently resetting its budget.

## Build the Frontend

The production build type-checks the project with TypeScript and then bundles
it with Vite:

```powershell
npm run build
```

Preview the production build locally:

```powershell
npm run preview
```

Preview uses the same API proxy as development. To serve the built files on
another host, forward `/api/health` and `/api/research` to the backend and
strip the `/api` prefix. Keep the UI and API on the same origin. Model settings
are available on the loopback workspace. Keep that settings route off public
reverse proxies.

## Configuration

Application settings are defined in `backend/app/core/config.py`. They are read
from `WRA_`-prefixed environment variables or from a `.env` file at the
repository root. Copy `.env.example` to `.env` to get started, and never commit
a populated `.env` file.

| Variable | Default | Description |
| --- | --- | --- |
| `WRA_APP_NAME` | `Web Research Agent` | Application name. |
| `WRA_ENVIRONMENT` | `development` | One of `development`, `testing`, or `production`. |
| `WRA_HOST` | `127.0.0.1` | Backend bind host. |
| `WRA_PORT` | `8000` | Backend port, from 1 to 65535. |
| `WRA_RESEARCH_DATABASE_PATH` | `.research-jobs.sqlite3` | Local SQLite path for durable research jobs. |
| `WRA_SEARCH_PROVIDER` | `duckduckgo` | Active search provider: `duckduckgo` or `tavily`. |
| `TAVILY_API_KEY` | unset | Tavily Search API key; required only when Tavily is selected. |
| `WRA_MODEL_PROVIDER` | unset | Select `ollama`, `openai`, `anthropic`, `google`, or `openai-compatible` to enable text generation. |
| `WRA_MODEL_NAME` | unset | Model name or tag served by the selected endpoint. |
| `WRA_MODEL_TIMEOUT_SECONDS` | `60` | Timeout in seconds for HTTP operations against the model endpoint. |
| `WRA_LOCAL_MODEL_ENDPOINT` | `http://127.0.0.1:11434/v1` when selected | Ollama API base URL. |
| `WRA_CLOUD_MODEL_ENDPOINT` | unset | HTTPS API base URL for a cloud provider. |
| `WRA_CLOUD_MODEL_API_KEY` | unset | Bearer token required when the cloud adapter is selected. |

Optional integration values may be left blank. Blank values are ignored, and
missing optional credentials do not prevent startup. Invalid values (for
example, a port outside the valid range) raise a validation error when settings
are loaded. If `WRA_SEARCH_PROVIDER` is unset, the search registry falls back to
DuckDuckGo.

## Search Providers

Both adapters implement the same synchronous `SearchProvider` interface and
return normalized `{title, url, snippet?, provider}` results. No search HTTP
endpoint is exposed yet; the adapters are used directly by Python code and by
the test suite.

### DuckDuckGo (default, no key)

Uses the documented DuckDuckGo Instant Answer JSON endpoint. It requires no
credentials or paid account and is useful for adapter development, but it is
limited to instant answers and related topics rather than full web-result
ranking. Ordinary keyword questions may return no source even after a bounded
follow-up search. For general web research, explicitly configure a search
provider with demonstrated keyword coverage, such as the optional Tavily
adapter below. A public URL in the question can still be fetched directly
through the guarded retriever; that does not establish keyword discovery.

### Tavily (optional, API key required)

The Tavily adapter uses the documented
`POST https://api.tavily.com/search` endpoint with bearer-token authentication
and `max_results`, `search_depth`, and `query` request fields. Tavily documents
a maximum of 20 results per request; the adapter clamps larger interface limits
to 20. Results are normalized from Tavily's `results[].title`,
`results[].url`, and optional `results[].content` fields.

To enable Tavily locally:

1. Create or edit the `.env` file at the repository root. It is ignored by Git.
2. Set the key exactly as follows, replacing the placeholder with your own key:

   ```dotenv
   TAVILY_API_KEY=your_tavily_key
   WRA_SEARCH_PROVIDER=tavily
   ```

3. Do not put credentials in source files or `.env.example`. The `.env.example`
   file contains only an empty placeholder.

Tavily access and usage limits are governed by Tavily's current terms and
account plan. No free-tier guarantee is made here.

Run a real search through the configured adapter from the `backend` directory:

```powershell
python -c "from app.core.config import Settings; from app.search.base import SearchRequest; from app.search.registry import get_configured_provider; print(get_configured_provider(Settings()).search(SearchRequest(query='local AI', limit=2)))"
```

Provider failures are exposed as clear, sanitized exceptions. API keys are held
in `SecretStr` values and are never included in provider reprs or error
messages. Search tests use mocked HTTP transports, so no network access or
credentials are needed for `pytest`.

## Fetch and extract a webpage

Call the fetcher from Python. From the `backend` directory with the
environment active:

```python
from app.web import WebpageFetchError, WebpageFetcher

try:
    source = WebpageFetcher().fetch("https://docs.python.org/3/library/contextvars.html")
    print(source.url, source.title)
    print(source.extracted_text[:400])
except WebpageFetchError as error:
    print(error.code, error.status_code, str(error))
```

The fetcher returns a `Source` with the final response URL, title, extracted
text, media type, and UTC retrieval time, plus a description and same-origin
canonical URL when present. Extraction favors `main` or `article` and falls back
to the document body. Treat all returned text and metadata as untrusted.

The fetcher checks the [Robots Exclusion Protocol](https://www.rfc-editor.org/rfc/rfc9309)
policy before each new page origin. A missing policy (HTTP 404 or 410) permits
fetching. Unavailable policies fail closed. Published crawl intervals are
applied within a fetch, and HTTP 429 is returned to the caller without retrying.
Callers that schedule multiple fetches must coordinate their per-origin request
rates across jobs.

Defaults are a 20-second budget, a 2 MB HTML body limit, and five page
redirects. System DNS resolution uses the operating system's own timing and
can take longer than the fetch budget. Only public HTTP(S) destinations on
ports 80 or 443 are allowed. The client uses direct connections and verifies
each resolved destination before connecting. Responses must be HTML or XHTML
and use identity content encoding. The extractor supports server-rendered text.

## Collect sources in a research corpus

Create a `ResearchCorpus` for each research run. Pass it search results with
`add_search_result(result, query=...)` and successful webpage extractions with
`add_source(page, requested_url=...)`. The optional requested URL records where
that fetch started when the page's final URL is different.

```python
from app.corpus import ResearchCorpus
from app.search.base import SearchRequest
from app.search.registry import get_configured_provider

corpus = ResearchCorpus()
request = SearchRequest(query="Python programming language", limit=3)
for result in get_configured_provider().search(request):
    corpus.add_search_result(result, query=request.query)
```

- `get(url)` checks whether a URL is already known and has extracted text.
  URL identity ignores fragments and normalizes host names and default ports
  while preserving paths and query strings. Canonical links are kept as
  metadata because a page's canonical claim can be wrong.
- `sources()` returns discovered and retrieved source records.
  `discoveries(url)` preserves the observed URLs, providers, queries, titles,
  and snippets that led to a source.
- `documents()` returns each unique extracted body together with all source
  URLs that supplied it. Deduplication normalizes line endings and surrounding
  blank lines. Search snippets never enter the documents collection. A
  successful repeat retrieval replaces that URL's stored content and preserves
  its source ID.

The corpus is in memory and is owned by one research coordinator per run.
It can be used directly from Python or through the research executor.

## Generate text with a local or cloud model

For local inference, start Ollama with a locally installed chat model. Use
`ollama list` to find its tag. Set the following values in the project-root
`.env`, replacing the example tag with your installed model if needed.

```dotenv
WRA_MODEL_PROVIDER=ollama
WRA_MODEL_NAME=qwen2.5-coder:1.5b
```

The local adapter uses Ollama's Chat Completions endpoint and requires no API
key. To run Ollama in local-only mode, set `OLLAMA_NO_CLOUD=1` before starting
it. See the [Ollama documentation](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features).

For a cloud model, select one of the supported native providers (`openai`,
`anthropic`, or `google`) or `openai-compatible`. Set `WRA_MODEL_NAME`, store
the bearer/API token in the ignored `.env` as `WRA_CLOUD_MODEL_API_KEY`, and
provide an HTTPS base URL in `WRA_CLOUD_MODEL_ENDPOINT` when the provider does
not have a built-in default. OpenAI-compatible endpoints should include any
required version path such as `/v1`; the adapter appends `/chat/completions`.
Prompts are sent to the selected endpoint, which may charge for requests.

From the `backend` directory with the Python environment active, run the
same code for either provider.

```python
from app.llm import ModelMessage, ModelProviderError, ModelRequest, get_configured_model_provider

try:
    provider = get_configured_model_provider()
    response = provider.generate(ModelRequest(
        messages=(ModelMessage(role="user", content="In one sentence, define a research corpus."),),
        max_output_tokens=128,
    ))
    print(response.text)
    print(response.finish_reason, response.usage)
except ModelProviderError as error:
    print(error.code, error.status_code, str(error))
```

The interface returns one text completion, the provider and model identifiers,
and token counts when reported. A `length` finish reason means the text may be
incomplete. Provider failures use sanitized error codes, and a generation call
makes no automatic retries or fallback calls. This Python interface is available
independently of the HTTP job runner.

### Edit model preferences in Fieldnote

Open **Settings → Research model** to choose Ollama, an OpenAI-compatible
provider, or **Disabled**. Enter the model name and request timeout, then
select **Save model settings**. The backend saves those preferences in the
ignored `.model-settings.json` file. They override the corresponding values
from the environment or `.env` the next time Python loads a model provider.
The model endpoint URLs and cloud key are configured on the backend through
the environment or `.env`. Fieldnote only receives an indication that the
cloud endpoint and key have been configured.

### Plan an investigation

The planner uses Chat Completions JSON mode to decompose the question into one to
six focused tasks. Each task contains one to three search phrases. The planner
validates the structure, rejects truncated output and direct links, and provides
a deduplicated query sequence while preserving the original question and each
task's query associations. For JSON generation, the Ollama adapter requests
reasoning off where supported so the output allowance is available for the plan.

```python
from app.llm import get_configured_model_provider
from app.models.research import ResearchRequest
from app.planning import plan_research

request = ResearchRequest(question="Compare SQLite and PostgreSQL for concurrent writes and backup options.")
plan = plan_research(request, get_configured_model_provider())
print(plan.model_dump_json(indent=2))
print(plan.search_queries)
```

A malformed plan raises `ResearchPlanningError`. An endpoint failure preserves
the original `ModelProviderError` category.

### Execute a research plan

Submit a question in Fieldnote or use the HTTP job API. The runner builds a
plan using the selected model, interleaves search phrases across tasks, and
adds search observations and retrieved webpages to the corpus. For this pass
it attempts up to eight distinct searches, considers up to three results per
search, and attempts up to eight distinct page fetches. It skips known
duplicates and continues after individual search or retrieval failures.

If text was collected, the job reports `partial` with the actual sources and
extracted text. Answer synthesis comes in a later phase. If no accessible
text was collected, the job reports `failed`. DuckDuckGo Instant Answers
can return few results, and sites can restrict access to those results.
When the first pass has empty or failed searches, the configured model is asked
for up to four non-redundant follow-up phrases. A follow-up pass runs at most
once and remains within the eight-page fetch budget. The Python
`app.execution.collect_research` entry point also exposes the executed plan,
search observations, follow-up queries, and deduplicated documents in its
corpus.

### Evidence evaluation (Phase 11)

Retrieved text is evaluated before any later answer synthesis. Claims are
accepted only when their quoted excerpt occurs verbatim in a retrieved source.
The evaluator records source relevance, retrieval provenance, independence
groups, exact excerpts, and one of `verified`, `corroborated`,
`weakly_supported`, `conflicting`, or `unknown` statuses. Identical retrieved
text is treated as dependent evidence rather than independent corroboration.
If evaluation cannot produce a valid claim, the sources remain available and
the report records the unresolved limitation.

Status meanings: `verified` means one retrieved source contains the exact
excerpt; `corroborated` means that direct support is present in multiple
independent source groups; `weakly_supported` means a source was associated
without a verified excerpt; `conflicting` means retrieved claims with the same
substantive topic disagree; and `unknown` means no supporting source was
verified.

The depth audit found no in-page link-following path in the current retriever:
`app.web.extract.extract_html` returns text and canonical metadata but does not
extract ordinary `a[href]` links. The bounded executor may follow a small
number of discovered links when collecting deeper evidence, preserving the
parent URL and reason in the research trace while applying the same robots,
network, redirect, size, and page-fetch budgets.

### Budgets and recovery (Phase 13)

Each configured run has explicit limits for total time, initial searches,
follow-up searches, page fetches, and retry attempts. Retryable search
failures are retried within that allowance; authentication and configuration
failures are not retried. When the deadline or a work limit is reached, the
job retains the evidence collected so far and marks the trace as budget
exhausted instead of looping indefinitely.

Retrieved PDFs are extracted with `pypdf` and preserve page boundaries in the
source model so later citations can identify the supporting page. Robots-
blocked, malformed, and unextractable documents are reported as limitations;
other collected evidence is retained.

### Core autonomous research engine (Phase 3)

The queued job service starts one local coordinator on API startup. It executes
the same bounded pipeline used by the synchronous toolkit: model planning,
deduplicated provider searches, HTML/PDF retrieval, discovered-link following,
adaptive follow-up searches, evidence evaluation, and citation-validated
synthesis. Search, page, retry, follow-up and whole-run limits are enforced;
the persisted progress trace records safe stages, queries, URLs, failures and
recovery without credentials. Provider failures retain collected evidence and
produce an explicit partial or failed result.

### Answer synthesis and citations (Phase 12)

When verified source text is available, the runner asks the configured model to
write a Markdown answer from the evidence report. The model must attach markers
such as `[C1]` to factual claims and provide an exact excerpt for each marker.
Fieldnote rejects markers for unknown sources, excerpts that do not occur
verbatim in the retrieved text, duplicate markers, and uncited answers. Valid
markers are converted to numbered Markdown links to the original source URL so
the existing report view can make them clickable. If synthesis fails, the job
stays partial and retains its sources, evidence report, and failure explanation.

### Public research API and job status (Phase 14)

`POST /research` creates a queued job, `GET /research/{job_id}` returns the
request, lifecycle status, timestamps, result, and sanitized error, and
`GET /research?limit=N` lists the newest jobs for a workspace. Job timestamps
are updated on queued-to-running and terminal transitions; process-local jobs
remain intentionally ephemeral until a later persistence phase.

### Frontend research workspace foundation (Phase 15)

The React workspace submits questions to the public job API, restores recent
server jobs into local history, polls queued/running jobs, and renders the
answer, evidence, sources, diagnostics, and settings states from real API
responses. Offline API errors leave the locally saved history available.
