# Document and media specification

## Implemented bounded request attachments

The research and conversation composer currently accepts at most six user-provided items: public HTTP(S) links, text-oriented files, text PDFs, and PNG/JPEG/WebP/GIF images. Per-item input is capped at 4 MiB, aggregate encoded data at approximately 11.2 MB, aggregate extracted text at 240,000 characters, and request JSON at 14 MiB. Text files are capped at 120,000 characters. The browser's aggregate file limit is 8 MiB; the server remains authoritative. Unsupported binary files, malformed base64, invalid PDF signatures and mismatched image signatures are rejected or recorded as retrieval limitations.

PDFs use the existing pypdf extraction path with page locators. Image attachments are sent to the selected model only when the adapter supports image input; the model is asked to transcribe visible material, not infer missing content. Transcriptions are labeled `vision_ocr`, remain untrusted user-provided content, and cannot establish a directly verified claim. A model without image support yields an explicit attachment limitation. Public links use the existing guarded fetch path; they are not fetched by the browser.

Attachment bytes/text are stored in the durable local research job request so queued work can resume after restart. Job status APIs expose attachment metadata only. Linked investigation runs may outlive a deleted conversation, so attachment data remains until its owning research run is deleted under the configured retention policy. Treat attached materials as sensitive and use local model routing when cloud disclosure is not acceptable.

Use one versioned report intermediate representation for UI, export and audit. Core fields include title, audience, question, abstract or executive summary when meaningful, objectives, scope, method, findings, claim IDs, comparisons, uncertainty, conclusion, references and appendices. Formal literature work may add background, literature review and study table. Label literature review, synthesis, analysis and original measurements as appropriate. A generated report may describe methods and evidence without representing itself as peer-reviewed.

## Ingestion and locators

| Format | Initial handling | Locator and limitations |
| --- | --- | --- |
| HTML | Existing BeautifulSoup extraction. Benchmark Trafilatura against baseline, preserving heading, anchors, links and publication metadata. Transform useful structured markup under policy. | Snapshot passage/anchor, visible and normalized offsets. Label extraction shortfall for dynamically rendered pages. |
| PDF | Baseline pypdf text extraction. Evaluate Docling and GROBID for layout and scholarly references. OCR candidate is OCRmyPDF plus Tesseract in restricted workers. | Physical page, optional printed label and bounding region. Invalid text order and OCR confidence are explicit. Counter-check multi-column text, rotated pages, tables and metadata. |
| DOCX, PPTX, XLSX | Parse recognized OOXML parts with bounded decompression and optional safe libraries. Preserve footnotes, tables and layouts where available. Parse formula text and cached values as data. | Heading/paragraph, slide/element or sheet/cell. Never execute macros or formulas from source. |
| Legacy DOC | Start as unsupported; evaluate Apache Tika or isolated LibreOffice conversion with explicit warning and original hash. | Conversion may alter layout. Require verified provenance and corruption fixtures. |
| CSV, TXT, Markdown | Decode bounded text, detect explicit format and use manual or validated delimiter/encoding. | Line/row/column and raw/normalized version. Guard against formula injection and malformed rows. |
| XML, JSON | Schema-aware parsing where possible. Limit nesting and disable external entity and external reference resolution. | Field path or line and extraction schema. |
| Scans, images and permitted transcripts | Retain source image or metadata according to rights. OCR and transcript alignment with explicit confidence and review. | Time interval, region or physical page. Describe OCR/transcript as derived, preserve original. |

Support side-by-side document revisions, section-level summaries, table comparisons, extraction of claims/entities and cross-document checks from pinned versions. Reject unexpected MIME types, archive expansion and unsafe operations. Track parser and model versions. Third-party document services are optional public-data pilots that require measured accuracy and approved retention. Compare against a controlled corpus before any upload. [pypdf text extraction](https://pypdf.readthedocs.io/en/stable/user/extract-text.html) · [Docling](https://docling-project.github.io/docling/) · [GROBID](https://grobid.readthedocs.io/en/latest/Introduction/) · [Apache Tika](https://tika.apache.org/docs/) · [OCRmyPDF](https://ocrmypdf.readthedocs.io/en/latest/)

## Output policy

Honor explicit deliverables when supported. Quick explanations default to in-app. Long narrative reports can offer a printable PDF or editable DOCX. Repeated measurable comparisons merit XLSX with assumptions. A presentation request yields PPTX designed for the audience. A research archive uses JSON and optionally Markdown/HTML. Show intended formats and avoid redundant render work. Exports take the latest user-selected report revision and rights policy.

| Output | Formatting and sourced structure | Validation |
| --- | --- | --- |
| PDF | Title and method, paginated narrative, tables/charts, figures with source/license, clickable footnotes, source appendix and metadata. Use print-template HTML with sandboxed WeasyPrint candidate; compare ReportLab for controlled rendering and accessibility. | Check page count, text, references, image bounds, overflow, fonts and accessibility of target output. |
| DOCX | Named styles, headings, accessibility text, citations as links, references, editable tables and appendices. Render and inspect, including page-break and repeated table headers. | Verify structure with python-docx, pack integrity and actual Word or LibreOffice layout. |
| XLSX | Readme/method and units, data tables, raw/reviewed distinction, citation and limitations sheets, typed dates and computed metrics. Publish chart with source references. | Recalculate approved formulas, reject unexpected external links and source formula execution. Validate formula values with a real spreadsheet engine. |
| PPTX | Objective, takeaway, evidence slides, source notes/appendix, readable charts and licensed imagery. | Render slides, check margins, overlap, font fallback, citations and accessible alternatives. |
| Markdown and HTML | Structured narrative, linked citation registry and sanitized markup, accessible chart/table alternatives. | Parse then validate headings, link schemes, images and references offline. |
| JSON and archive | Schema version, report revision, evidence locators, analysis artifacts, method and audit manifest. Include only authorized excerpts and blobs. | Schema and manifest checksum round-trip, no unrelated data and clear redaction records. |

Exports are generated by budgeted local workers. Create unpublished staging files, inspect content and layout, hash final successful files and publish only after validation. Keep source-dependent files synchronized to their canonical report revision, and label older outputs. If a renderer fails, show a per-format error and retain the valid report. [WeasyPrint](https://doc.courtbouillon.org/weasyprint/stable/) · [python-docx](https://python-docx.readthedocs.io/en/latest/) · [XlsxWriter](https://xlsxwriter.readthedocs.io/) · [python-pptx](https://python-pptx.readthedocs.io/en/latest/)

## Media rights and relevance

Discover technical figures, charts, maps, photographs, lectures and interviews only to answer an objective. Store asset type, source page, original asset URL, creator/publisher, license evidence, permitted operations, attribution, retrieval time, related version, findings and optional scoped path. For videos prefer original links and permitted metadata. Extract public or user-authorized transcripts when allowed, cite exact timestamps and distinguish platform subtitles from generated transcripts. Download only with permission and appropriate terms. For images and maps use explicit rights states for link, preview, cache, derivative, embed and redistribution. Unknown rights default to link and attribution metadata. Review variants and restrictions before reusing public-domain or Creative Commons material. Restrict remote hotlinks and automatic tile/video requests from private contexts. [Creative Commons licenses](https://creativecommons.org/cc-licenses/) · [YouTube terms](https://www.youtube.com/t/terms)
