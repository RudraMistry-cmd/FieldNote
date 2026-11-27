# Technical requirements document

This document defines engineering outcomes. Suggested targets are provisional gates for pilot work, measured using the [evaluation protocol](EVALUATION_AND_BENCHMARKS.md).

| ID | Requirement | Verification |
| --- | --- | --- |
| TR01 | Keep one engine/application service for API, UI and Python. Preserve baseline routes during versioned transition. | Contract fixture returns equivalent domain results through all entry points. |
| TR02 | Keep typed, separately testable interfaces for discovery, retrieval, parsers, models, scheduler, evidence and exporters. | Fakes exercise malformed, denied, timeout and rate-limited outcomes independently. |
| TR03 | Set a shared run deadline and cancel token. Reserve network, bytes, parser and token units before work, record charged usage and release unused reservations. | Fake-clock, worker-kill and deadline tests prove no unauthorized budget reset or late commit. |
| TR04 | Expose job progress from committed events, with loss-aware cursor replay. | Disconnect, replay, duplicate and expired cursor tests. |
| TR05 | Preserve exact locators and preceding versions for independently repeatable citations. | Export/reopen on saved permitted snapshot, then change the live source. |
| TR06 | Verify trust at every network/request boundary. Enforce origin budgets and access grants outside model control. | Network-denial, sandbox, revoke, log redaction and authorized positive cases. |
| TR07 | Restrict parsers/renderers by OS process privileges, CPU/wall/memory/input/expansion and output caps. | Controlled fixtures yield bounded failures and usable remaining evidence. |
| TR08 | Reference local artifacts from transactional metadata, with checksums, GC and safe backup/restore. | Kill mid-write, recover orphan blobs and verify export manifest. |
| TR09 | Keep fast local read paths. Target p95 health and metadata retrieval under 300 ms in the chosen fixture, excluding startup. First meaningful evidence target under 30 s for quick runs against stable reference sources. | Log OS, provider latency, GPU/CPU/RAM, corpus size and percentiles. |
| TR10 | Support unattended recovery with zero committed checkpoint losses in fault tests, and auditable degradation. | Restore from forced termination and reconcile all committed operation identities. |
| TR11 | No paid or cloud dependency is mandatory for local model/runtime usage. Enforce credential and data-class routing controls. | Run an end-to-end local inference case and confirm no model egress. Record external search and fetching connections separately. |
| TR12 | Meet WCAG 2.2 AA targets for core workflows. Use responsive layout and reduced motion. | Keyboard and assistive-tech review, responsive checks and automated contrast/rule checks. |
| TR13 | Document setup, migration, backup, supported runtimes, resource profiles, errors and security assumptions. | Reproduce in a clean Windows user environment without Docker. |
| TR14 | Scheduled and specialized research uses a declared purpose, scoped sources, policy and explicit run caps. | Reproducible schedule occurrences, authorization, decline and disable tests. |

## Interface contracts

SearchAdapter accepts query, locale, date/domain filters, limit, allowance and context. It returns normalized discovery rows with provider, original URL and observation details. RetrievalAdapter accepts lead, deadline, policy and grant reference. It returns a typed observation with access result, redirect lineage and optionally a scoped asset reference. Extractor accepts immutable input and parser bounds, then returns normalized passages and visible mapping warnings. ModelAdapter accepts bounded messages, schema, timeout and routing classification, then returns validated output, model snapshot and usage. Tool methods return structured error codes, retry hints and safe messages. Credentials resolve behind each approved adapter.

Job execution, source admissibility, data policy, lifecycle and artifact checks are deterministic authority. LLM calls can recommend changes within schemas and may receive rejected-validation feedback. They never bypass limits or decide permissions. Validate structured output semantically as well as syntactically. Scope untrusted input and parser outputs before context assembly.

## Hardware and portability

Reference development hardware is Windows with an RTX 4050 6 GB and 24 GB RAM. Begin with a small quantized local model, one simultaneous generation, bounded prompt length and CPU fallback. Benchmark candidate model tags and context sizes before setting defaults. Document install footprints, peak RAM/VRAM, wall and power trade-offs. This reference envelope does not limit later architecture. Preserve Docker-free startup. Distribute driver and model dependencies through documented supported installers and licenses. [Ollama FAQ](https://docs.ollama.com/faq)

## Observability and security gates

Configurable local metrics should include stage retries, per-provider timeout/rate-limit counts, parser memory/bytes, coverage, errors, charge estimates and actual usage where reported. Event payloads must pass a dedicated contract with URL query redaction, sensitivity, size cap and reproducible event ID. Core log sampling excludes private content. Treat browser and parser isolation as release prerequisites for the corresponding features. Keep rollback and restore instructions versioned alongside every new migration.
