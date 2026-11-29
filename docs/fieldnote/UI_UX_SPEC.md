# UI and UX specification

## Project workspace extension

Projects use the existing forest-green editorial language, typography, controls, focus states, and motion timings. The workspace uses a project index, evidence-first detail sections, explicit empty/error/confirmation states, and responsive stacked layouts below 900px. Evidence badges include text labels so status is not conveyed by color alone.

## Brand asset and system

Use the existing 256 × 256 PNG in frontend/public/fieldnote-icon.png at permitted app/favicon surfaces. The inspected raster is a dark green rounded square with a warm off-white notebook symbol and green lowercase “f.” Keep its aspect ratio, colors and internal shapes. The master wordmark/composite reference was unavailable during audit. Request authoritative light/dark lockups, source SVG or high-resolution transparent PNG, square 512/1024 icon, ICO/PNG favicon set, maskable variant and safe-area guidance before shipping the final kit. Generate size variants from the provided master only after approval. Use FieldNote casing. Use the raster on warm off-white or a compatible dark surface with contrast, and a plain text FieldNote label where an approved wordmark is needed.

The implementation uses Newsreader and Manrope. Retain this editorial pairing as a candidate, with locally available fonts and system fallbacks. Propose semantic tokens for surfaces, text, accent, borders, focus, status and evidence labels. Assign colors alongside text/icons, with four- to eight-pixel spacing increments and consistent typography scale. Review the logo reference and ask for preferred mood and workspace density before substantial visual design. See [Open questions](OPEN_QUESTIONS_AND_RISKS.md).

## Workspaces

| Surface | Required interaction |
| --- | --- |
| Conversations | Default entry point with a searchable conversation list, ordered question and reply history, research stage, citations, follow-up composer, and archive controls. Collapse the layout into one column on narrow viewports. |
| Home and start | Autosize question field, ensure visible submit control, select or accept recommended depth, view overrides and permitted providers, see recent jobs and projects. Suggested questions set meaningful expectations. |
| Active run | Pin original intent, objectives, gaps and current activity. Provide timeline, nested objective tree and source/claim counts. Show policy and limits, supported pause/cancel, blocked access and latest committed activity. |
| Results | Open a summary and scrollable detailed report with local citations. Source explorer filters by read/discovered/unavailable, type, date and lineage. Citation opens excerpt, page, source URL and verification state. Show contradictions and unresolved objectives. |
| Projects | Lists, topic collections, pinned findings, source versions, notes, annotations, history and continuation. Clearly mark restrictions, freshness and inherited versus new evidence. |
| Browser and accounts | Show purpose, site, grant scope, session type, expiry, disconnect and auditable actions. Browser interaction is an explicitly scoped handoff. |
| Document center | Filter versioned files by run and format, preview allowed artifacts, retry failed renders, show source revision and license limitations. |
| Settings | Model and search providers, browser access, defaults, appearance, resource limits, retention and approved notifications. Keys remain outside ordinary inputs unless a future trusted integration uses a secure secret-entry control. |
| Monitoring and advanced views | Show schedules, last/next check, access failures, watch keywords, diff reason, briefing provenance and stop button. Provide reviewed entity, review and comparative panels when those capabilities ship. |

## Interaction and acceptance

Use progressive enhancement and a stable URL for a run or report. Compact viewport places report first, with accessible source and progress panels as drawers or stacked sections. Preserve selected pane and focus through rerenders. Use real disabled and loading states and distinguish slow provider, lost connection, stale snapshot, empty evidence and permission action. Announce meaningful stage changes through a polite live region and throttle high-volume updates. Screen-reader labels and names accompany evidence markers and icon-only controls. Include skip links and full keyboard navigation, predictable focus return, large touch targets and semantic tables. Respect high contrast, zoom, text scaling and reduced motion. Motion is purposeful, typically 150–350 ms, and uses the existing motion/react dependency where appropriate. Controls appear only when functional. [WCAG 2.2](https://www.w3.org/TR/WCAG22/)

Before each UI phase closes, inspect desktop and mobile, narrow width, dark/light, keyboard navigation, reduced motion, offline response, partial report and lengthy document layout. Record visual defects with viewport and reproduction and distinguish those from changes made to baseline code.
