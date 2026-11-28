# Phase 4 global assistant

Conversations are FieldNote’s default research entry point. The existing
Investigations view remains available for standalone research and full reports.
Start a conversation, submit a question, and follow the real job stage as it
changes. Replies show validated citation links and the linked run’s source URLs.
Refreshing restores the selected conversation from local browser selection and
the stored history from the API.

## Local API

All paths below are relative to `/v1/conversations`. In local Vite development
the frontend proxies `/api/v1/conversations` to the backend. Other deployments
must route this namespace through their existing local API boundary.

| Method and path | Behavior |
| --- | --- |
| POST / | Create with an optional title and return 201 |
| GET / | List newest first, filter active or archived, and search title and stored message text with `q` |
| GET /{id} | Return the conversation and ordered messages |
| PATCH /{id} | Rename with `title` |
| POST /{id}/messages | Append a question and assistant reply reference and return 201 |
| POST /{id}/archive or /restore | Change archive state |
| DELETE /{id} | Remove messages and normal lookup/search visibility, return 204 |

Message submission accepts `text` up to 2,000 characters and optional
`reuse_verified`. A newly linked run is queued or may already be running when
the response is read. The client polls the detail route until active runs reach
their next stable state. Invalid requests return a generic 422 without echoing
input. Sending to an archived conversation returns 409.

## Verification

Run `pytest -q tests/test_conversations.py` from the backend. With the local
frontend running, run `python tests/conversation_smoke.py` from the frontend for
a deterministic browser check. Add `--live` for a real question and follow-up
using the configured providers. The browser check uses Python Playwright and
installed Chrome by default.

On Nov 28, 2026, a local Chrome run used Google Gemini
`gemini-3.1-flash-lite`. “What is RAM?” retained six sources and rendered five
citation links in a partial reply (`truncated;repair_truncated`). “How does it
differ from an SSD for a personal computer?” queued a separate job with one prior
question and rendered six citation links across five retained sources in a
partial reply (`invalid_marker;repair_provider_timeout`). Both turns and their
citation links restored on refresh. Normal live synthesis remains unverified
for these questions.

## Data and research behavior

SQLite migration 3 adds conversation and message tables alongside the existing
job repository. Each write updates the conversation revision. Messages use a
stable insertion order, retain reply relationships, and point to research run
IDs. A new turn and its queued job are committed together. The existing worker
claims the job. The conversation API reads status, answer, and source references
from that job without copying retrieved text or exposing provider completions.
Deleting a conversation leaves its linked research jobs in Investigations.

Each fresh run keeps the current question and up to four earlier user questions
from the same conversation, capped at 500 characters each. Earlier questions
can resolve references such as “it.” They confer no evidentiary support.
Assistant prose and results from other conversations are excluded from this
context.

New and revised questions run fresh research. An explicit reuse action on the
same most recent question can replay directly verified passages with the source
links and original run date. Missing or insufficient evidence queues fresh
research. The replay makes no claim about current conditions.

The initial implementation uses single-user local storage and polls the
selected conversation’s full transcript. Long histories may need paging and
incremental refresh. Local source failures and provider timeouts continue to
use the underlying research engine’s partial and failed states.
