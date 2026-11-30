"""Conservative coverage checks over retained, attributable evidence."""

import re
from collections.abc import Sequence

from app.models.evidence import EvidenceReport, EvidenceStatus, QuestionFacet
from app.models.source import Source
from app.models.synthesis import SynthesisRecord

_STOP = set("a an the is are was were does do can should would will what when where which how who why "
            "by of for in on it under to with without between please explain compare versus vs and or "
            "using use provide give list identify describe discuss cite sources source tell about "
            "that this from support says say report original document section guideline item"
            .split())
_NUMBERS = {name: i for i, name in enumerate(
    ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
)}
_URL = re.compile(r"https?://[^\s<>]+", re.I)
_COMPARISON = re.compile(r"(?:\bcompare\s+|\bdifference between\s+)?(.+?)\s+(?:versus|vs\.?|and)\s+(.+?)(?:\s*[:;]\s*|\s+(?:on|for|in terms of|across)\s+)(.+)", re.I)
_SECTION = re.compile(r"\b(?:section|guideline|chapter)\s+(\d+(?:\.\d+)*)(?![\d.])", re.I)
_VERSION = re.compile(r"\b(?:v(?:ersion)?\.?\s*|release\s+)(\d+(?:\.\d+)*)(?![\d.])", re.I)
_DOCUMENT_VERSION = re.compile(r"\b[A-Z][A-Z0-9-]{1,20}\s+(\d+\.\d+(?:\.\d+)*)\b")
_NUMBERED_VERSION = re.compile(r"\b\d+\.\d+(?:\.\d+)*\b")


def terms(value: str) -> set[str]:
    return {word.removesuffix("s") if len(word) > 4 else word
            for word in re.findall(r"[a-z0-9_]+", _URL.sub("", value).lower())
            if word not in _STOP}


def material_facets(question: str, planned: Sequence[str]) -> list[QuestionFacet]:
    question = re.split(r"\n\s*\n(?:Task objective:|Assume familiarity|Explain for someone)", question, maxsplit=1)[0]
    original = re.split(r"\s+(?:use|cite|give the (?:section|physical page|page number|page locator))\b",
                        _URL.sub("", question).strip(), maxsplit=1,
                        flags=re.I)[0].strip(" .?")
    comparison = _COMPARISON.fullmatch(original) if re.search(r"\b(compare|difference|versus|vs)\b", original, re.I) else None
    facets = []
    if comparison:
        left, right, dimensions = comparison.groups()
        for dimension in re.split(r"\s*,\s*|\s+and\s+", dimensions):
            for subject, other in ((left.strip(), right.strip()), (right.strip(), left.strip())):
                facets.append(QuestionFacet(label=f"{subject} — {dimension}", subject=subject,
                                            other_subject=other, criterion=dimension))
    else:
        split = [part.strip(" .?") for part in re.split(r"[?;]|\s+and\s+(?=(?:how|what|when|why|where|which|does|is)\b)", original, flags=re.I) if part.strip(" .?")]
        labels = split or list(planned[:1])
        facets.extend(QuestionFacet(label=label, criterion=label) for label in dict.fromkeys(labels) if label)
    section = _SECTION.search(question)
    version = _VERSION.search(original) or _DOCUMENT_VERSION.search(original)
    pdf_requested = bool(re.search(r"\.pdf(?:\b|[?#])|\bPDF\b", question, re.I))
    page_requested = bool(re.search(r"\b(?:physical page|page number|page locator)\b", question, re.I))
    if page_requested:
        facets.append(QuestionFacet(label="Physical page of the requested material", criterion=original,
                                    requires_page=True))
    count = re.search(r"\b(?:list|name|identify|what(?: are)?)\s+(?:the\s+)?(\d+|"
                      + "|".join(_NUMBERS) + r")\b", original, re.I)
    explicit_items = re.split(r"(?m)(?:^|\s)(?:\d+[.)])\s+", original)
    if len(explicit_items) > 2:
        facets.extend(QuestionFacet(label=item.strip(), criterion=item.strip()) for item in explicit_items[1:] if item.strip())
    elif count:
        raw_count = count[1].lower()
        number = int(raw_count) if raw_count.isdigit() else _NUMBERS[raw_count]
        # Large unspecified lists remain explicitly unanswered without expanding the budget.
        if number > 1:
            facets.append(QuestionFacet(label=f"All {number} requested items", criterion=original, item_count=number))
    for index, facet in enumerate(facets, 1):
        facet.id = f"facet-{index}"
        facet.section = section[1] if section else None
        facet.version = version[1] if version else None
        facet.requires_pdf = pdf_requested
    return facets


def passage_relevant(facet: QuestionFacet, excerpt: str, source: Source, context: str = "") -> bool:
    if facet.requires_pdf and not source.pages:
        return False
    if facet.section:
        start = re.compile(rf"(?im)^\s*(?:(?:guideline|section|chapter)\s+)?{re.escape(facet.section)}(?:[.)]|\s+)(?!\d)")
        boundary = re.compile(r"(?im)^\s*(?:guideline|section|chapter)\s+\d+")
        # Require the passage inside the referenced section, allowing continuation onto later PDF pages.
        body = source.extracted_text or ""
        allow_heading = facet.requires_page or bool(re.search(r"\b(title|heading)\b", facet.criterion, re.I))
        sections = (body[match.start():end.start() if (end := boundary.search(body, match.end())) else len(body)].lstrip()
                    for match in start.finditer(body))
        if not any(excerpt in section and (allow_heading or excerpt not in section.partition("\n")[0])
                   for section in sections):
            return False
    if facet.version:
        versions = _VERSION.findall(f"{source.title} {context} {excerpt}") or _NUMBERED_VERSION.findall(source.title)
        if facet.version not in versions or any(value != facet.version for value in versions):
            return False
    if facet.subject:
        subject = terms(facet.subject)
        other = terms(facet.other_subject or "") - subject
        text = terms(excerpt)
        source_identity = terms(source.title)
        if not subject <= text and (not subject <= source_identity or (other and (other <= source_identity or other <= text))):
            return False
    criterion = terms(_DOCUMENT_VERSION.sub("", _VERSION.sub("", _SECTION.sub("", facet.criterion))))
    criterion -= terms(facet.subject or "") | _NUMBERS.keys()
    matched = criterion & terms(excerpt)
    return bool(criterion) and len(matched) >= max(1, (len(criterion) + 1) // 2)


def assess_coverage(facets: list[QuestionFacet], evidence: EvidenceReport, synthesis: SynthesisRecord,
                    sources: Sequence[Source]) -> list[QuestionFacet]:
    by_url = {source.url: source for source in sources}
    results = []
    for facet in facets:
        citations = [citation for citation in synthesis.citations if citation.url in by_url and
                     (not facet.requires_page or any(citation.locator == f"page {page.page_number}" and citation.excerpt in page.text
                                                     for page in by_url[citation.url].pages)) and
                     passage_relevant(facet, citation.excerpt, by_url[citation.url])]
        conflicting = any(assessment.status is EvidenceStatus.CONFLICTING and assessment.direct_support and
                          any(reference.url in by_url and passage_relevant(facet, excerpt, by_url[reference.url])
                              for reference in assessment.sources for excerpt in assessment.excerpts)
                          for assessment in evidence.assessments)
        numbered = {}
        for citation in citations:
            numbered.setdefault(citation.url, set()).update(
                int(match[1]) for match in re.finditer(r"(?m)^\s*(\d+)[.)]\s+\S", citation.excerpt)
            )
        covered = bool(citations) and (not facet.item_count or (facet.item_count <= 100 and
                          any(set(range(1, facet.item_count + 1)) <= items for items in numbered.values())))
        status = "conflicting" if conflicting else "supported" if covered else "unanswered"
        results.append(facet.model_copy(update={"status": status, "citation_numbers": [item.number for item in citations]}))
    return results
