# Project Workspace Specification

Phase 5 adds durable, single-user project workspaces on the existing SQLite research store. A project groups conversations, linked research runs, pinned source metadata and excerpts, saved findings, notes, and inspectable memory records. Research jobs remain owned by the global job store; deleting a project removes its links and artifacts but retains the historical research job.

## Scope and provenance

Project instructions, notes, memory, and conversation text are untrusted reference context. Only evidence that already passed the research engine's source and excerpt validation is saved as a finding. Conversion records preserve the original conversation and record selected message IDs and imported artifact categories. No conversational statement is promoted to verified knowledge automatically.

## Isolation

Global conversations do not read project context unless a project association is explicit. A conversation can belong to at most one project. Project context is bounded to instructions, two recent notes, three saved findings, two pinned source excerpts, and the current conversation's bounded history. Projects cannot read another project's rows.

## Persistence and deletion

Project tables use foreign keys and schema migration 4 in the existing SQLite database. Archive is reversible. Delete soft-deletes the project row and removes project sources, findings, notes, memory, conversions, conversation links, and research-run links. Existing project-scoped graph, analysis, workflow, and monitor cleanup also runs. A conversation explicitly attached or converted from global history is detached and remains globally available. A conversation first associated by a project message follows conversation deletion: its messages, summary, and subject state are removed and direct reads are denied. Ordinary historical research jobs remain in global history, including their input snapshots; workflow child jobs follow the workflow cleanup policy. Earlier workspace exports remain independently restorable. This operation is not a complete historical-data purge.

## API

The versioned routes are rooted at `/v1/projects`: CRUD, `/instructions`, `/conversations`, `/research-runs`, `/sources`, `/findings`, `/notes`, `/memory`, `/convert`, and `/context`. They reuse the existing conversation service and research worker.
