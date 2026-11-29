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

Each conversation stores its active subject candidates and originating user
message IDs. Migration 7 stores them in the same SQLite transaction as the
user turn and linked research job. On first use of a pre-migration history,
FieldNote can recover the subject from the last four user turns. Deleting a
conversation deletes its subject records with its messages.

The conversation retains the original user wording. A reference such as
“it” is resolved before creating the research job. The job records the
standalone question and subject. If multiple subjects are plausible,
FieldNote asks which one the user means. That reply creates no research job.
An explicit correction or switch replaces the active subject. A comparison can
retain multiple candidates for later clarification.

A single-subject job requires the exact label, including any release number
and variant, in its search phrases. A drifted planner query is discarded or
replaced using the standalone question. The research trace exposes the
resolved subject, standalone question, queries sent, and sources rejected for
subject mismatch. Evidence passages from mixed model pages must be attributable
to the selected subject. Questions explicitly asking for units such as watts
require a numeric value in that unit. Context selects the subject and current
retrieval supplies evidence.

Subject detection uses names, version patterns, and clearly quoted labels
from user messages. It cannot infer every informal name or alias. Use the exact
full name when the intended subject cannot be inferred.

On Nov 29, 2026, a visible Chrome run with Ollama `llama3.2:3b` and Tavily
submitted “What are the specifications of the Infinix GT 30 Pro?” and then
“How much watt charging does it support?”. The follow-up took 42.74 seconds
and recorded the same originating user message in the subject context. Job
`802272b7-0b52-484b-aff3-82f694671b3f` dispatched four GT 30 Pro queries for
charging power, fast charging, minimum charging power, and maximum charging
power. Its [retained citation](https://www.gsmarena.com/infinix_gt_30_pro-review-2841p3.php)
attributed 45W wired charging to GT 30 Pro. The answer was partial because
two other pages could not be retrieved. Chrome reported zero console errors.

After restarting the isolated backend, a new Chrome session reopened the same
conversation and sent the same follow-up. Job
`c14cd278-950c-4d59-8119-d4cc4b0168f5` took 38.07 seconds. It used the same
originating message ID, all four dispatched queries retained GT 30 Pro, and
the citation resolved to the same exact passage. The two retrieval failures
kept the answer partial. Chrome again reported zero console errors.

New and revised questions run fresh research. An explicit reuse action on the
same most recent question can replay directly verified passages with the source
links and original run date. Missing or insufficient evidence queues fresh
research. The replay makes no claim about current conditions.

The initial implementation uses single-user local storage and polls the
selected conversation’s full transcript. Long histories may need paging and
incremental refresh. Local source failures and provider timeouts continue to
use the underlying research engine’s partial and failed states.
