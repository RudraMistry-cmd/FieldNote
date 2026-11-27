# Browser and account access specification

FieldNote exposes two routes through a common policy layer. Programmatic discovery accepts configured search, feeds, sitemaps, allowlisted APIs and scholarly or technical indexes. Direct HTTP retrieves safe public HTML and documents. The browser worker reads dynamic sites or serves scoped interactive research actions. Both routes record the discovery, access decision, document version, evidence, errors and consumed budget.

## Route selection

| Condition | Preferred route and escalation |
| --- | --- |
| Broad discovery | Search API or permitted index. Parallel provider use is explicit and bounded. Search payloads receive only permitted text. |
| Known public HTML, XML, RSS or PDF | Direct HTTP. Prefer specific authoritative document URLs and conditional requests when a previous version exists. |
| Thin extraction or script-rendered page | Try public browser only if policy allows it and the source merits its higher cost. |
| Ordinary website search or paginated public result | Navigate with typed read-oriented capabilities and scoped form fields. Use allowlisted domain/action rules, navigation budget and an observable trace. |
| Logged-in permitted source | Prefer an official scoped connector when the user has granted one. Otherwise choose a dedicated browser grant with explicit purpose. |
| Access denial, paywall, manual challenge, unsupported format | Record the result, suggest authorized next options and seek alternative evidence. Pause only when user participation is required. |

Optionally use hosted extraction for public material under explicit configuration, legal terms and data policy. Do not outsource network checks to an unverified service. Document provenance and retention for every adapter.

## Browser worker

Use Playwright with its compatible Chromium in a separate restricted process. A context separates cookies and storage for routine research. A context alone cannot contain a browser compromise or enforce host network policy. Use process/OS restrictions, protected profile roots and independently enforced egress for browsing, including redirects, subresources, popups, downloads, sockets and service-worker behavior. Deny local files, default host profile attachment, extensions, clipboard, device capabilities and app storage access by default. Disable arbitrary evaluation and external network access for parser processes. Launch the browser through a private channel, with no remote debugging service exposed. CDP is reserved for a reviewed compatibility need under process-local protection. Playwright documents lower fidelity for CDP versus its native connection protocol. [Playwright BrowserType](https://playwright.dev/python/docs/api/class-browsertype) · [Playwright authentication](https://playwright.dev/python/docs/auth)

The action gateway accepts semantic targets from the accessible tree or verified document links. Supported verbs include navigate, click research links, scroll, find visible text, read a bounded region, search with a permitted form, paginate and retrieve an eligible file. Capture origin, action class, timestamp, decision, page version and locator. Sensitive form fields, screenshots, HTML and full content remain limited to approved views. A link leaving a scoped domain undergoes a new route decision and uses a fresh public context if allowed. Deny external writes, purchases, submissions outside expressly classified site search and any action outside the user's grant. Handle challenge or interactive login via user takeover, with agent actions and sensitive captures suspended.

## Auth modes

| Mode | What user authorizes | Storage and revocation |
| --- | --- | --- |
| Explicit account connector | Provider scopes, site, workspace, purpose and data handling. | Prefer OAuth authorization code with PKCE where supported; vault access/refresh tokens, enumerate grants and clear on revoke. |
| Manual login | Human logs in via FieldNote's isolated visible browser. | Password stays in site UI. Agent sees allowed content after login and grant. Default ephemeral context expires at run end. |
| Temporary session | Existing FieldNote context available for one approved run or a short deadline. | Reference only, bound to subject/workspace/site and grant epoch. Close context and erase temporary state when expired. |
| Persistent session | Separate opt-in for reuse only within named sites and purpose. | Exclusive profile per workspace/account, encrypted where feasible, OS controls, rotation and automatic expiry. Validate complete revocation before release. |

Grant metadata is stored without secrets. Revocation atomically advances the grant epoch, closes associated contexts, requests supported provider token revocation and cancels associated work. The write barrier rejects in-flight observations captured at a stale epoch and removes inaccessible items from index results and caches. New provider reads and session reuse stop immediately. Local replay uses independently retained copies only when the predeclared rights and retention policy expressly permit post-revoke use. Otherwise hide content across citations, reports, graph, exports and search, show safe unavailable markers and schedule cleanup. Withdraw restricted artifacts still managed by FieldNote. User-exported copies are outside application control; disclose that boundary before export. No context crosses accounts or concurrent ownership boundaries. Private evidence is prohibited from cloud processing by default and requires separate user consent. [OAuth Security BCP, January 2025](https://www.rfc-editor.org/rfc/rfc9700)

## Verification

Use controlled ordinary fixtures for dynamic search, JS rendering, pagination, documents, manual login and two distinct sessions. Verify blocked private-network and filesystem access, denied redirects, bounded downloads, safe logs, broker crash, lease expiry and revocation. Use a separately permitted public dynamic site and approved account fixture for smoke checks. Track rendered extraction quality, latency, resource use and policy denial rates before enabling fallback by default.
