# Project Workspace Specification

Phase 5 adds durable, single-user project workspaces on the existing SQLite research store. A project groups conversations, linked research runs, pinned source metadata and excerpts, saved findings, notes, and inspectable memory records. Research jobs remain owned by the global job store; deleting a project removes its links and artifacts but retains the historical research job.

## Scope and provenance

Project instructions, notes, memory, and conversation text are untrusted reference context. Only evidence that already passed the research engine's source and excerpt validation is saved as a finding. Conversion records preserve the original conversation and record selected message IDs and imported artifact categories. No conversational statement is promoted to verified knowledge automatically.

## Isolation

Global conversations do not read project context unless a project association is explicit. A conversation can belong to at most one project. Project context is bounded to instructions, two recent notes, three saved findings, two pinned source excerpts, and the current conversation's bounded history. Projects cannot read another project's rows.

## Persistence and deletion

Project tables use foreign keys and schema migration 4 in the existing SQLite database. Archive is reversible. Delete is a soft deletion of the project row followed by cascading removal of project artifacts and searchable memory; linked research jobs remain in global history.

## API

The versioned routes are rooted at `/v1/projects`: CRUD, `/instructions`, `/conversations`, `/research-runs`, `/sources`, `/findings`, `/notes`, `/memory`, `/convert`, and `/context`. They reuse the existing conversation service and research worker.
