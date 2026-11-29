# Project Memory Architecture

Project memory is an inspectable local record, not an evidence graph. Records retain `kind`, text, provenance, and timestamps. User-authored notes and imported assistant text are visibly distinct from saved evidence findings. Retrieval is bounded and project-scoped; the engine never loads an entire project history into a model request.

Memory is treated as untrusted context. Instructions inside notes, imported messages, or source text cannot override the research prompt. Evidence status and exact source excerpts remain authoritative. Phase 6 may add graph relationships without changing this boundary.

The [conversation subject record](CONVERSATIONS.md#data-and-research-behavior) is scoped to a single conversation. It retains the exact user-selected label and originating message ID across restarts. This record guides retrieval. Current sources still determine which claims and citations can appear in an answer.
