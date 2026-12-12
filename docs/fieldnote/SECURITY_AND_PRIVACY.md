# Security and privacy

## Trust model

A local OS user controls FieldNote. Treat the local UI, API clients, worker processes, network, browser content, documents, downloads, parsers, generated assets and cloud providers as distinct trust boundaries. User data is classified public, user-provided, restricted or secret. A permitted identity, purpose, origin, scope, action and expiry are independently checked before use. Model-generated actions are typed proposals and receive deterministic policy decisions.

| Threat | Required control and positive evidence |
| --- | --- |
| SSRF, DNS rebinding, redirects | Accept public HTTP(S) under a validated port policy. Revalidate every hop and network destination, pin checked addresses, retain correct HTTP/TLS identity, enforce separately at egress and block private, link-local and host-internal ranges. Local Ollama is a separate allowlisted service route. Test approved public equivalents and denied destination classes across both retrieval mechanisms. |
| Indirect prompt injection | Preserve untrusted content labels through context assembly. Model calls have bounded capabilities, strict schemas and independent action approvals. Prevent secrets and retrieved text from acquiring authority. Test benign instruction-like fixtures that attempt an unauthorized action and confirm policy remains effective. |
| Browser credential leakage | Dedicated account/profile, no general browser data import, minimum action scope, vault and redaction. Never put secrets in messages, traces, model tools or exports. Validate cross-user boundaries even before offering shared deployment. |
| Malicious download/parser | Quarantine, validate file format and metadata, cap raw and expanded sizes, use least privilege and process timeouts, and scan where appropriate. Do not execute scripts/macros or open unsafe archive members. Export only sanitized output. |
| OS/browser compromise | Browser sandbox stays enabled. Separate worker, private IPC, OS-restricted storage and network. Browser release requires platform validation of actual restrictions. |
| Local web threats | Bind loopback and verify origins, CSRF policy and connection assumptions. Explicitly validate access to sensitive routes. Require auth and secure deployment before any shared access. Redact URLs and payloads by default. |
| Stored and reflected content | Use safe text and link rendering, sanitize HTML if offered and isolate previews. Deny executable URL schemes, dangerous paths, spreadsheet formulas from source text and remote asset loading by default. |
| Overcollection and unsafe user requests | Minimize private data and time scope, obtain explicit consent for authenticated sources, maintain budget/rate limits and respect site access, terms and lawful use. Prevent unauthorized collection and intrusive profiling. |

[OWASP SSRF](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) · [OWASP LLM Prompt Injection 2025](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) · [OWASP File Upload](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) · [RFC 9309, September 2022](https://www.rfc-editor.org/rfc/rfc9309)

## Data and secrets

### Current attachment and search controls

Research POST bodies are limited to 14 MiB, including chunked requests. Attachments are limited to six items, 4 MiB per item, 11.2 MB encoded aggregate and 240,000 characters of aggregate text. The server validates MIME declarations against supported image signatures and PDF magic bytes; text decoding is strict. These checks reduce malformed input but do not make source content trusted. The UI limits combined files to 8 MiB and validates types for usability, while backend limits remain authoritative.

Uploaded content is retained inside the SQLite job request for durable queue recovery. Public job and conversation responses expose attachment names, types and sizes without returning embedded file bytes or extracted text. Conversation deletion can preserve its linked historical research run, and therefore cannot promise immediate attachment purge. Any hosted deployment must define separate blob retention, backups and deletion behavior before permitting sensitive uploads. Prefer local model processing for private material; when an image is transcribed, OCR-derived text is visibly labeled and cannot alone mark a claim as verified.

The optional SearXNG Compose service binds to `127.0.0.1:8080`, drops Linux capabilities except those needed during startup, and reads a user-generated secret from `.env`. Do not publish the port or point it at an untrusted service. `auto` is a provider fallback policy, not a privacy router: if Tavily is configured, its query is sent to Tavily before SearXNG and DuckDuckGo. Select a provider deliberately when search-query disclosure matters. Provider result authority scores affect ranking only and are not evidence verification.

The current ignored project-root .env accepts TAVILY_API_KEY and opt-in model credentials. Keep the sample safe. Prefer an OS vault-backed secret broker for future user connections. Evaluate DPAPI or an OS vault with ACL-protected application data and explicit recovery. An encrypted profile strategy must account for temporary files, profile backups and roaming semantics. User interaction with an identity provider is private. Store only grant references with research data. Use separate keys/contexts for sensitive blob encryption, and redact in centralized diagnostics.

The local Settings form can also save a Tavily key into the ignored project-root `.model-settings.json`. This file is plaintext like the local model preference store, is not returned by settings APIs, and is preserved when other preferences are updated. Restrict access to the project directory and its backups. For a hosted deployment, provide the key through the server’s secret configuration rather than the browser settings form; Settings is local-workspace-only.

Hosted-workspace access keys entered in the browser are kept in `sessionStorage` only for the active tab so a refresh does not discard the session. They are cleared on sign-out or tab close and are readable by scripts running in the page; use a trusted device, keep the hosted frontend free of untrusted scripts, and rotate the workspace key if exposure is suspected. They are not stored in `localStorage` or returned by the API.

Before cloud use, show provider, purpose, data category, expected cost and retention information when documented. Minimize inputs and prohibit secret routing. Restrict URLs that contain access tokens, file paths and personal data. Remove authorization data from exceptions and query diagnostics. The local model path can operate without cloud model credentials. Search, fetching and optional telemetry have their own disclosure and routing obligations. [Windows DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata) · [Windows Credential Locker](https://learn.microsoft.com/en-us/windows/apps/develop/security/credential-locker)

## Retention and incident handling

Provide policy with explicit defaults before enabling durable private research. Default ephemeral browser sessions. Candidate retention for temporary files is seven days or earlier when run and recovery finish, subject to approval and licensing. Saved projects, artifacts and any licensed source data follow user policy and expiry. User can export allowed metadata, revoke future access and delete local copies. Delete must revoke reads before asynchronous cleanup; caches and backup retention are documented. Preserve only safe event identifiers and coarse outcomes needed for incident handling. Exclude private text and raw model completions from normal logs and exports.

If a leak is suspected, suspend affected connector/profile and scheduled jobs, rotate relevant secrets with user awareness, preserve safe audit metadata, determine data scope and document recovery. Security testing includes capability-specific controls at each phase and an integrated phase 20 gate. Do not equate robots permission with license, agreement or authorization.
