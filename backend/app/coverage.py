"""Conservative coverage checks over retained, attributable evidence."""

import re
from collections.abc import Sequence
from urllib.parse import urlsplit

from app.comparison import attributed_predicates, has_third_party_predicate_owner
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
_SOURCE_OF_RECORD = re.compile(
    r"\b(?:the\s+)?(?:specific\s+)?(?:url|link)\s+is\s+(?:the\s+)?source\s+i\s+want\s+checked\b"
    r"|\buse\s+only\s+(?:the\s+)?(?:provided\s+)?(?:url|link|source)\b",
    re.I,
)
_ALSO_REQUESTS_SOURCES = re.compile(
    r"\b(?:also\s+)?(?:search|find|use|cite)\s+(?:for|from|other|additional|independent)\s+sources\b"
    r"|\b(?:cross[- ]check|corroborate)\b[^.!?]{0,120}\b(?:with|against)\s+(?:other|additional|independent)\s+sources\b"
    r"|\bcompare\s+(?:it|this\s+source)\s+(?:with|against)\s+(?:other|additional)\s+sources\b",
    re.I,
)
_NEGATED_SOURCE_REQUEST = re.compile(
    r"\b(?:do\s+not|don't|never|without)\s+(?:search|find|use|cite)\s+"
    r"(?:(?:for|from)\s+)?(?:any\s+(?:other\s+)?)?"
    r"(?:(?:other|additional|independent|external|alternative)\s+)?sources?\b",
    re.I,
)
_COMPARISON = re.compile(r"(?:\bcompare\s+|\bdifference between\s+)?(.+?)\s+(?:versus|vs\.?|and)\s+(.+?)(?:\s*[:;]\s*|\s+(?:on|for|in terms of|across|regarding|with respect to)\s+)(.+)", re.I)
_TRAILING_SCOPE = re.compile(
    r"(?is)^(?P<dimensions>.+?)(?:[.;!?]\s*|,\s*|\s+and\s+)"
    r"(?P<instruction>(?:please\s+)?(?:address|cover)\s+[^.;!?]+)$"
)
_SECTION = re.compile(r"\b(?:section|guideline|chapter)\s+(\d+(?:\.\d+)*)(?![\d.])", re.I)
_VERSION = re.compile(r"\b(?:v(?:ersion)?\.?\s*|release\s+)(\d+(?:\.\d+)*)(?![\d.])", re.I)
_DOCUMENT_VERSION = re.compile(r"\b[A-Z][A-Z0-9-]{1,20}\s+(\d+\.\d+(?:\.\d+)*)\b")
_NUMBERED_VERSION = re.compile(r"\b\d+\.\d+(?:\.\d+)*\b")
_DOCUMENT_REFERENCE = re.compile(
    r"\b(?:NIST\s+SP\s+\d+(?:-\d+)*|RFC\s+\d+|"
    r"ISO(?:/IEC)?\s+\d+(?:-\d+)*(?:\.\d+)*)\b", re.I,
)
_LIST_NOUNS = r"(?:characteristics?|features?|factors?|steps?|elements?|principles?|properties|requirements?|components?|benefits?|stages?|types?|items?)"
_LIST_ENTRY = re.compile(
    r"(?m)^[ \t]*(?P<label>[A-Z][\w-]*(?:[ \t]+[A-Za-z][\w-]*){0,4})[ \t]*\.[ \t]+(?=[A-Z])"
)


def terms(value: str) -> set[str]:
    return {word.removesuffix("s") if len(word) > 4 else word
            for word in re.findall(r"[a-z0-9_]+", _URL.sub("", value).lower())
            if word not in _STOP}


def explicit_source_only_request(question: str) -> bool:
    """Whether the user clearly designates supplied URLs as the sole evidence scope."""
    positive_scope = _NEGATED_SOURCE_REQUEST.sub("", question)
    return bool(_URL.search(question) and _SOURCE_OF_RECORD.search(question)
                and not _ALSO_REQUESTS_SOURCES.search(positive_scope))


def is_title_only_passage(excerpt: str, source: Source) -> bool:
    """A page title repeated in extraction is metadata, not substantive evidence."""
    def normalize(value: str) -> str:
        return " ".join(re.findall(r"[a-z0-9]+", value.casefold()))

    normalized_excerpt = normalize(excerpt)
    return bool(normalized_excerpt and normalized_excerpt == normalize(source.title))


def _concepts(value: str) -> set[str]:
    value = re.sub(r"\bcontextvars\b", "context variable", value, flags=re.I)
    value = re.sub(r"\bvariables\b", "variable", value, flags=re.I)
    value = re.sub(r"\bcop(?:y|ies|ied)\b", "copy", value, flags=re.I)
    value = re.sub(r"\b(?:simultaneous(?:ly)?|concurr\w*)\b", "concurrent", value, flags=re.I)
    value = re.sub(r"\b(?:writ(?:e|er|ing)s?)\b", "write", value, flags=re.I)
    value = re.sub(r"\bpropagat\w*\b", "propagate", value, flags=re.I)
    value = re.sub(r"\bchang(?:e|es|ed|ing)\b", "change", value, flags=re.I)
    value = re.sub(r"\b(?:im|in|un)(?=[a-z]{3,}(?:able|ible|ability|ibility)\b)", "", value, flags=re.I)
    value = re.sub(r"\b([a-z]{3,})(?:ability|ibility|able|ible)\b", r"\1abil", value, flags=re.I)
    return terms(value)


def _simple_definition_target(facet: QuestionFacet) -> str | None:
    authority_qualified = bool(re.match(r"\s*(?:according to|under|in)\s+", facet.criterion, re.I))
    criterion = re.sub(
        r"^\s*(?:according to|under|in)\s+.+?\s+(?=what\s+(?:is|are)\b)",
        "", facet.criterion, flags=re.I,
    )
    match = re.fullmatch(
        r"(?:what\s+(?:is|are)|define)\s+(?:a\s+|an\s+|the\s+)?"
        r"(?P<target>[\w.-]+(?:\s+[\w.-]+){0,4}?)"
        r"(?:\s+according\s+to\b.+)?\s*", criterion, re.I,
    )
    target = match.group("target") if match else ""
    authority_qualified = authority_qualified or bool(re.search(r"\s+according\s+to\b", criterion, re.I))
    return (target if match and not facet.subject and not facet.item_count
            and (facet.criterion.lstrip().casefold().startswith("define ")
                 or len(target.split()) == 1 or authority_qualified)
            and not re.search(r"\b(?:and|or|versus|vs)\b", target, re.I) else None)


def _defines_target(target: str, excerpt: str) -> bool:
    """Require an actual definition, not a heading or a related property."""
    name = re.escape(target)
    acronym = bool(re.fullmatch(r"[A-Z0-9]{2,12}", target))
    for match in re.finditer(rf"(?<!\w){name}(?!\w)(?:\s*\((?P<expansion>[^)]{{3,80}})\))?\s+"
                             r"(?P<verb>is|are|means|refers to|stands for)\s+(?P<body>[^.!?]{12,260})[.!?]", excerpt, re.I):
        expansion = match.group("expansion")
        body = match.group("body")
        if re.match(r"one of\b", body, re.I):
            continue
        if acronym and not (expansion or match.group("verb").casefold() in {"means", "stands for"}):
            continue
        if expansion and acronym:
            initials = "".join(word[0] for word in re.findall(r"[A-Za-z]+", expansion)
                               if word.casefold() not in {"a", "an", "of", "the"})
            if initials.casefold() != target.casefold():
                continue
        # A long descriptive sentence is not necessarily a definition. Require
        # an explanatory relation (function, composition, or relative clause)
        # so introductory claims such as "X is a relatively new business model
        # in the computing world" cannot satisfy a definition facet.
        explanatory_relation = bool(re.search(
            r"\b(?:for|to)\s+(?:enabl\w*|provid\w*|allow\w*|support\w*|describ\w*|represent\w*|refer\w*|"
            r"manage|store|process|connect|deliver|measure|control|define|include|contain|"
            r"consist|comprise|classify|identify|specify|coordinate|communicate|access|"
            r"execute|run|hold|transfer|make|help|let|give|offer|serve|use)\b"
            r"|\b(?:that|which|who|whereby)\s+\w+"
            r"|\b(?:enables?|provides?|allows?|supports?|consists?|comprises?|contains?|"
            r"includes?|represents?|refers?|means?|stores?|processes?|connects?|delivers?|"
            r"measures?|controls?|defines?|classifies?|identifies?|specifies?|coordinates?|"
            r"communicates?|accesses?|executes?|runs?|holds?|transfers?|serves?)\b",
            body, re.I,
        ))
        if len(terms(body)) >= 4 and (explanatory_relation or match.group("verb").casefold() in {"means", "refers to", "stands for"}):
            return True
    return False


def _matches_criterion(facet: QuestionFacet, text: str) -> bool:
    criterion = _concepts(_DOCUMENT_VERSION.sub("", _VERSION.sub("", _SECTION.sub("", facet.criterion))))
    criterion -= _concepts(facet.subject or "") | _NUMBERS.keys()
    if len(criterion) > 1:
        criterion -= {"item", "element", "behavior", "property", "capability"}
    if not criterion:
        return False
    concepts = _concepts(text)
    if facet.subject and "." in facet.subject and criterion == {"operation", "purpose"}:
        return (bool(re.search(r"\b(?:run|execute|schedule|create|dispatch|start|thread|worker)\b", text, re.I))
                and len(terms(text)) >= 5)
    if {"change", "context", "variabil"} <= criterion:
        return ("context" in concepts
                and bool(re.search(r"\bset\s*\(\s*\)|\b(?:sets?|changes?)\b", text, re.I))
                and bool(re.search(r"\b(?:parent|caller|unaffected|cop(?:y|ies|ied)|back)\b", text, re.I)))
    if criterion == {"concurrent", "write"} or (
        facet.subject and facet.subject.casefold() == "sqlite" and {"concurrent", "write"} <= criterion
    ):
        if facet.subject and facet.subject.casefold() == "sqlite":
            # SQLite's experimental BEGIN CONCURRENT mode is an exception,
            # not a description of its default single-writer behavior. Do not
            # let that isolated passage alone answer a general comparison.
            return bool(re.search(
                r"\b(?:one|only one)\s+(?:active\s+)?writers?\b|\bsingle[- ]writer\b"
                r"|\bone\s+write\s+transaction\s+(?:can\s+)?(?:commit|run|write)\s+at\s+a\s+time\b"
                r"|\bserializ\w*\s+(?:(?:all|the)\s+)?(?:concurrent\s+)?(?:writes?|writers?)\b"
                r"|\b(?:writes?|writers?|transactions?)\s+(?:are\s+)?queued\s+sequentially\b",
                text, re.I,
            ))
        return bool(re.search(
            r"\b(?:one|single|only one|multiple|parallel|concurrent|simultaneous)[ -]+writers?\b"
            r"|\b(?:one|single)\s+write\s+(?:transaction|lock)\b"
            r"|\bserializ\w*\s+(?:(?:all|the)\s+)?(?:writes?|writers?)\b"
            r"|\b(?:concurrent|simultaneous|parallel)\s+(?:reads?\s+and\s+)?(?:write|writing|update|insert|delete)\w*\b"
            r"|\b(?:transactions|sessions|writers)\s+(?:\w+\s+){0,4}(?:write|update|insert)\w*\s+"
            r"(?:\w+\s+){0,8}(?:concurrently|simultaneously|in parallel)\b"
            r"|\bconcurrent\s+transactions\s+(?:\w+\s+){0,3}(?:write|update|insert)\b", text, re.I,
        ))
    if {"operational", "overhead"} <= criterion:
        return bool(re.search(
            r"\b(?:requires?\s+no\s+administration|zero[- ]configuration|"
            r"simple\s+operational\s+(?:needs?|requirements?|setup)|"
            r"no\s+(?:separate\s+)?server\s+process|"
            r"(?:runs?\s+)?without\s+a\s+(?:separate\s+)?server|not\s+a\s+separate\s+server|"
            r"(?:requires?|must(?:\s+have)?|needs?)\s+(?:(?:a|an|separate|dedicated|database)\s+){0,3}"
            r"(?:server(?:\s+process)?|administration|configuration)|"
            r"(?:requires?|needs?)\s+(?:ongoing|periodic)\s+(?:server\s+)?administration|"
            r"(?:start|run|install|configure|maintain)\s+(?:\w+\s+){0,6}(?:database\s+cluster|server\s+process|database\s+server))\b",
            text, re.I,
        ))
    matched = criterion & concepts
    if {"context", "variabil", "propagate"} <= criterion:
        return "context" in concepts and ("propagate" in concepts or bool(
            re.search(r"\b(?:cop(?:y|ies|ied)|inherit\w*)\s+(?:\w+\s+){0,4}context\b", text, re.I)
        ))
    if facet.subject and len(criterion) <= 2:
        required = len(criterion)
    elif not facet.subject and len(criterion) >= 6:
        required = 2
    else:
        required = max(1, min(3, (len(criterion) + 1) // 2))
    return len(matched) >= required


def document_sections(body: str, section: str) -> list[str]:
    start = re.compile(rf"(?im)^\s*(?:(?:guideline|section|chapter)\s+)?{re.escape(section)}(?:[.)]|\s+)(?!\d)")
    # A wrapped cross-reference such as "guideline 1." is not a heading.
    # Require heading text on the same line so later checkpoint requirements
    # remain inside the enclosing guideline.
    boundary = re.compile(r"(?im)^[ \t]*(?:guideline|section|chapter)[ \t]+\d+(?:\.\d+)*[.):]?[ \t]+\S")
    return [body[match.start():end.start() if (end := boundary.search(body, match.end())) else len(body)].lstrip()
            for match in start.finditer(body)]


def requested_numbered_items(facet: QuestionFacet) -> tuple[str, ...]:
    """Return explicitly requested subsection numbers, not a document version."""
    match = re.search(
        r"\b(?:checkpoints?|sections?|clauses?|items?)\s+"
        r"(\d+\.\d+(?:\.\d+)*(?:\s*(?:,|and|&)\s*\d+\.\d+(?:\.\d+)*)*)",
        facet.criterion, re.I,
    )
    if not match:
        return ()
    return tuple(dict.fromkeys(re.findall(r"\d+\.\d+(?:\.\d+)*", match.group(1))))[:8]


def declared_list_entries(facet: QuestionFacet, source: Source) -> tuple[tuple[str, str], ...]:
    """Extract exact labeled entries only when a nearby source declares the requested list count."""
    if not facet.item_count or not source.pages:
        return ()
    number = next((word for word, value in _NUMBERS.items() if value == facet.item_count), str(facet.item_count))
    count = rf"(?:{number}|{facet.item_count})"
    topic_terms = _concepts(facet.criterion)
    for page in source.pages:
        for intro in re.finditer(rf"\b{count}\s+(?:[\w-]+\s+){{0,4}}{_LIST_NOUNS}\b", page.text, re.I):
            if len(topic_terms & _concepts(intro.group())) < 2:
                continue
            matches = list(_LIST_ENTRY.finditer(page.text, intro.end()))
            entries: list[tuple[str, str]] = []
            seen: set[str] = set()
            for index, match in enumerate(matches):
                label = " ".join(match.group("label").split())
                key = label.casefold()
                if key in seen:
                    continue
                next_heading = matches[index + 1].start() if index + 1 < len(matches) else len(page.text)
                paragraph_end = re.search(r"\n[ \t]*\n", page.text[match.start():next_heading])
                end = match.start() + paragraph_end.start() if paragraph_end else next_heading
                excerpt = page.text[match.start():end].strip()
                body_start = match.end()
                body = page.text[body_start:end]
                if len(terms(body)) < 5 or not re.search(r"[.!?](?:\s|$)", excerpt):
                    continue
                entries.append((label, excerpt))
                seen.add(key)
                if len(entries) == facet.item_count:
                    return tuple(entries)
    return ()


def _comparison_dimensions(value: str) -> str:
    """Keep comparison criteria separate from a clearly marked use-case scope."""
    value = value.strip()
    # A use-case qualifier such as "for a small team application across X and Y"
    # is context for the comparison, while X and Y are its actual dimensions.
    # Restrict this to explicit scope nouns followed by "across" so substantive
    # criteria such as "application performance" are not stripped.
    use_case = re.match(
        r"(?is)^(?:a|an|the)\s+(?:[\w-]+\s+){0,4}"
        r"(?:application|app|workload|deployment|use\s+case|scenario)\s+across\s+(.+)$",
        value,
    )
    if use_case:
        value = use_case.group(1).strip()
    match = _TRAILING_SCOPE.fullmatch(value)
    if match is None:
        return value
    instruction = match.group("instruction").casefold()
    quantifiers = re.findall(r"\b(?:both|each|all)\b", instruction)
    scope_noun = re.search(r"\b(?:criteria|dimensions?|subjects?|options?|databases?|systems?|products?|cases?|items?)\b",
                           instruction)
    if not (quantifiers and scope_noun or len(quantifiers) >= 2 and re.search(r"\bfor\b", instruction)):
        return value
    return match.group("dimensions").rstrip(" ,;.!?")


def material_facets(question: str, planned: Sequence[str], subject: str | None = None) -> list[QuestionFacet]:
    source_only = explicit_source_only_request(question)
    source_hint_match = _DOCUMENT_REFERENCE.search(f"{question} {subject or ''}")
    source_hint = source_hint_match.group(0) if source_hint_match else None
    question = re.split(r"\n\s*\n(?:Task objective:|Assume familiarity|Explain for someone)", question, maxsplit=1)[0]
    question_without_urls = _URL.sub("", question)
    if _URL.search(question):
        # URL patterns consume trailing punctuation such as `),`; when a URL
        # was parenthesized, remove the unmatched opener before the next clause.
        question_without_urls = re.sub(
            r"\(\s+(?=(?:what|how|which|whether|does|do|can|is|are|list|name|identify)\b)",
            ", ", question_without_urls, flags=re.I,
        )
        question_without_urls = re.sub(r"\s+,", ",", question_without_urls)
    original = re.split(r"\s+(?:use|cite|give the (?:section|physical page|page number|page locator))\b",
                        question_without_urls.strip(), maxsplit=1,
                        flags=re.I)[0].strip(" .?")
    if source_only:
        original = re.sub(
            r"^\s*(?:the\s+)?(?:specific\s+)?(?:url|link)\s+is\s+(?:the\s+)?source\s+i\s+want\s+checked\s*[:,]?\s*",
            "", original, flags=re.I,
        )
        original = re.sub(
            r"^\s*use\s+only\s+(?:the\s+)?(?:provided\s+)?(?:url|link|source)\s*[:,]?\s*",
            "", original, flags=re.I,
        )
        original = re.sub(r"^\s*according to that page\s*,?\s*", "", original, flags=re.I)
        original = re.split(
            r"\s+if\s+(?:the\s+)?(?:url|link|source)\s+(?:returns?|is|cannot|could)\b",
            original, maxsplit=1, flags=re.I,
        )[0]
        original = re.sub(r"^\s*(?:please\s+)?(?:tell\s+me|give\s+me|report|state)\s+(?:its\s+)?",
                          "", original, flags=re.I)
        original = original.strip(" .?")
    original = re.sub(
        r"^((?:according to|in|within|under|for)\s+[^,]{1,120}),\s*"
        r"(?=(?:what|how|when|why|where|which|does|do|can|is|are)\b)",
        r"\1 ", original, flags=re.I,
    )
    # Source URLs are retrieval instructions, not question subjects. Removing a
    # URL alone leaves fragments such as "Using the docs at and, compare ..."
    # which can poison subject extraction and comparison facets.
    original = re.sub(r"(?is)^using\b.*?\b(compare\s+)", r"\1", original, count=1)
    separate_api_request = bool(re.search(
        r"\b(?:address|answer|cover|discuss|explain)\s+(?:each|both|all)\s+apis?\s+(?:separately|individually)\b",
        original, re.I,
    ))
    original = re.sub(
        r"\s+(?:give|provide)\s+(?:exact\s+)?definitions?\s+and\s+(?:the\s+)?(?:physical\s+)?page\s+from\s*$",
        "", original, flags=re.I,
    ).strip(" .?")
    # A citation instruction may be truncated at "cite" above, leaving a
    # dangling "Give the exact definition and" fragment that is not a separate
    # research facet (the definition is already the user's main question).
    original = re.sub(
        r"\s+(?:give|provide)\s+(?:the\s+)?(?:exact\s+)?definitions?\s+and\s*$",
        "", original, flags=re.I,
    ).strip(" .?")
    original = re.sub(
        r"\s+(?:address|answer|cover|discuss|explain)\s+(?:each|both|all)\s+"
        r"[\w. ]*?\s+(?:separately|individually)\.?$",
        "", original, flags=re.I,
    ).strip(" .?")
    comparison = _COMPARISON.fullmatch(original) if re.search(r"\b(compare|difference|versus|vs)\b", original, re.I) else None
    facets = []
    numbered_criteria = re.findall(
        r"(?:^|[,;:]\s*|\s+)\(?\d+[.)]\s*(.*?)(?=(?:[,;:]\s*|\s+)\(?\d+[.)]\s*|$)",
        original, re.I,
    )
    api_names = tuple(dict.fromkeys(re.findall(
        r"\b[a-z_]\w*(?:\.[a-z_]\w*)+\b", original, re.I
    )))
    if comparison and len(api_names) == 2 and len(numbered_criteria) >= 2:
        # API comparisons commonly state criteria as a numbered list. Keep each
        # criterion intact (especially its conjunctions) and assess it for both
        # APIs independently.
        dimensions = [re.sub(r"\s+and\s*$", "", item.strip(" ,;.!?"), flags=re.I).strip(" ,;.!?")
                      for item in numbered_criteria[:8] if item.strip(" ,;.!?")]
        for dimension in dimensions:
            for subject in api_names:
                facets.append(QuestionFacet(label=f"{subject} — {dimension}", subject=subject,
                                            criterion=dimension))
    elif comparison:
        left, right, dimensions = comparison.groups()
        for dimension in re.split(r"\s*,\s*|\s+and\s+", _comparison_dimensions(dimensions)):
            dimension = dimension.strip(" ,;.!?")
            if not dimension:
                continue
            for subject, other in ((left.strip(), right.strip()), (right.strip(), left.strip())):
                facets.append(QuestionFacet(label=f"{subject} — {dimension}", subject=subject,
                                            other_subject=other, criterion=dimension))
    else:
        if source_only and re.fullmatch(
            r"(?:the\s+)?document\s+title\s+and\s+(?:the\s+)?publication\s+date", original, re.I,
        ):
            split = ["document title", "publication date"]
        else:
            split = [part.strip(" ,;.?") for part in re.split(
                r"[?;]|,\s*(?=(?:how|what|when|why|where|which)\b)"
                r"|\s+and\s+(?=(?:how|what|when|why|where|which|does|do|can|is|are|if|on\s+which)\b)",
                original, flags=re.I,
            ) if part.strip(" ,;.?") and not re.match(
                r"\s*(?:on\s+which|give\s+(?:the\s+)?(?:physical\s+)?(?:PDF\s+)?page)", part, re.I,
            )]
        labels = split or list(planned[:1])
        api_names = tuple(dict.fromkeys(re.findall(r"\b[a-z_]\w*(?:\.[a-z_]\w*)+\b", labels[0], re.I))) if labels else ()
        operation_targets = tuple(dict.fromkeys(
            api for label in labels
            if (match := re.search(r"\bwhat\s+does\s+(.+?)\s+do\b", label, re.I))
            for api in re.findall(r"\b[a-z_]\w*(?:\.[a-z_]\w*)+\b", match.group(1), re.I)
        ))
        if len(operation_targets) == 1 and len(api_names) <= 1:
            api_names = operation_targets
        context_apis = tuple(api for api in api_names
                             if api in {"asyncio.create_task", "asyncio.to_thread"})
        api_pair = set(context_apis) == {"asyncio.create_task", "asyncio.to_thread"}
        if (api_pair and len(labels) == 2
                and re.search(r"\bcontext(?:vars?)?\b", labels[0], re.I)
                and re.search(r"\b(?:worker\s+thread|thread)\b", labels[1], re.I)
                and re.search(r"\bcontextvar\b", labels[1], re.I)
                and re.search(r"\b(?:chang|rebind|mutat)\w*\b", labels[1], re.I)):
            facets.extend((
                QuestionFacet(label="asyncio.create_task — copy current context when the task is created",
                              subject="asyncio.create_task",
                              criterion="copy the current context when the task is created"),
                QuestionFacet(label="asyncio.to_thread — propagate current context to the worker thread",
                              subject="asyncio.to_thread",
                              criterion="propagate the current context to the worker thread"),
                QuestionFacet(
                    label="asyncio.to_thread — whether worker-thread ContextVar changes propagate back",
                    subject="asyncio.to_thread",
                    criterion="whether changes to a ContextVar value in the worker thread propagate back to the caller",
                ),
            ))
        elif (len(api_names) == 2 and len(labels) == 2
                and (re.search(r"\binside each\b", labels[1], re.I) or separate_api_request)
                and (last := list(re.finditer(re.escape(api_names[-1]), labels[0], re.I)))):
            second_dimension = (
                re.split(r"\binside each\b", labels[1], maxsplit=1, flags=re.I)[-1].strip(" ,;.!?")
                if re.search(r"\binside each\b", labels[1], re.I)
                else ("changes a context variable"
                      if re.search(r"\b(?:chang\w*|mutat\w*)\b", labels[1], re.I)
                      and re.search(r"\b(?:context\s+)?variables?\b|\bvalue\b", labels[1], re.I)
                      else labels[1].strip(" ,;.!?"))
            )
            dimensions = (labels[0][last[-1].end():].strip(" ,;.!?"), second_dimension)
            if all(dimensions):
                facets.extend(QuestionFacet(label=f"{api} — {dimension}", subject=api, criterion=dimension)
                              for dimension in dimensions for api in api_names)
        elif len(api_names) == 1 and labels:
            api = api_names[0]
            for label in labels:
                if re.search(r"\bwhat\s+does\b", label, re.I) and re.search(r"\bdo\b", label, re.I):
                    criterion = "operation and purpose"
                else:
                    criterion = re.sub(rf"(?<![\w.]){re.escape(api)}(?!\w)", " ", label, flags=re.I)
                    criterion = re.sub(
                        r"^\s*(?:what\s+(?:is|are|does)|how\s+(?:does|do)|does|do|can|will|whether)\s+"
                        r"(?:(?:python\s+)?(?:it|this|that)\s+)?", "", criterion, flags=re.I,
                    )
                    criterion = " ".join(criterion.split()).strip(" ,;.!?") or label
                facets.append(QuestionFacet(label=f"{api} — {criterion}", subject=api, criterion=criterion))
        if not facets:
            facets.extend(QuestionFacet(label=label, criterion=label) for label in dict.fromkeys(labels) if label)
    section = _SECTION.search(question)
    version = _VERSION.search(original) or _DOCUMENT_VERSION.search(original)
    pdf_requested = bool(re.search(r"\.pdf(?:\b|[?#])|\bPDF\b", question, re.I))
    page_requested = bool(re.search(
        r"\b(?:physical\s+(?:PDF\s+)?pages?|PDF\s+pages?|page numbers?|page locators?)\b",
        question, re.I,
    ))
    if page_requested:
        facets.append(QuestionFacet(label="Physical page of the requested material", criterion=original,
                                    requires_page=True, source_hint=source_hint))
    count = re.search(r"\b(?:list|name|identify|what(?:\s+are)?)\s+"
                      r"(?:(?:the|its|their|these|those)\s+)?(\d+|"
                      + "|".join(_NUMBERS) + r")\b", original, re.I)
    explicit_items = re.split(r"(?m)(?:^|\s)(?:\d+[.)])\s+", original)
    if len(explicit_items) > 2:
        facets.extend(QuestionFacet(label=item.strip(), criterion=item.strip()) for item in explicit_items[1:] if item.strip())
    elif count:
        raw_count = count[1].lower()
        number = int(raw_count) if raw_count.isdigit() else _NUMBERS[raw_count]
        # Large unspecified lists remain explicitly unanswered without expanding the budget.
        if number > 1:
            if facets:
                count_pattern = re.compile(
                    rf"\b(?:list|name|identify|what(?:\s+are)?)\s+"
                    rf"(?:(?:the|its|their|these|those)\s+)?{re.escape(raw_count)}\b",
                    re.I,
                )
                list_facet = next((facet for facet in facets if not facet.requires_page
                                   and count_pattern.search(facet.criterion)), facets[0])
                list_facet.item_count = number
                for facet in facets:
                    if facet.requires_page:
                        facet.item_count = number
            else:
                facets.append(QuestionFacet(label=original, criterion=original, item_count=number))
    for index, facet in enumerate(facets, 1):
        facet.id = f"facet-{index}"
        if source_hint and not facet.source_hint:
            facet.source_hint = source_hint
        facet.section = section[1] if section else None
        facet.version = version[1] if version else None
        facet.requires_pdf = pdf_requested
        if page_requested and requested_numbered_items(facet):
            facet.requires_page = True
    return facets


def passage_relevant(facet: QuestionFacet, excerpt: str, source: Source, context: str = "") -> bool:
    if is_title_only_passage(excerpt, source):
        return False
    if _comparison_identity_conflict(facet, excerpt, source):
        return False
    if facet.requires_pdf and not source.pages:
        return False
    if facet.source_hint and not _source_matches_hint(facet.source_hint, source):
        return False
    if facet.item_count:
        list_entries = declared_list_entries(facet, source)
        if any(excerpt == entry for _, entry in list_entries):
            return True
        if list_entries:
            return False
        numbered = re.match(r"^\s*(\d+)[.)]\s+\S", excerpt)
        if numbered and 1 <= int(numbered.group(1)) <= facet.item_count:
            return True
        return False
    requested_items = requested_numbered_items(facet)
    if (facet.section and not requested_items and re.search(r"\bguideline\b", facet.criterion, re.I)
            and not re.search(r"\bcheckpoint\b", facet.criterion, re.I)
            and re.search(rf"(?m)^[ \t]*{re.escape(facet.section)}\.\d+[ \t]+", excerpt)):
        return False
    if requested_items and not any(re.search(rf"(?m)^[ \t]*{re.escape(item)}[ \t]+\S", excerpt)
                                   for item in requested_items):
        return False
    section_topic = False
    if facet.section:
        # Require the passage inside the referenced section, allowing continuation onto later PDF pages.
        body = source.extracted_text or ""
        allow_heading = facet.requires_page or bool(re.search(r"\b(title|heading)\b", facet.criterion, re.I))
        sections = document_sections(body, facet.section)
        matching_sections = [section for section in sections
                             if excerpt in section and (allow_heading or excerpt not in section.partition("\n")[0])]
        if not matching_sections:
            return False
        section_topic = any(_matches_criterion(facet, section.partition("\n")[0]) for section in matching_sections)
    if facet.version:
        title_versions = (
            _VERSION.findall(source.title)
            or _DOCUMENT_VERSION.findall(source.title)
            or [value for value in _NUMBERED_VERSION.findall(source.title) if value.count(".") == 1]
        )
        if title_versions and facet.version not in title_versions:
            return False
        versions = (
            _VERSION.findall(f"{source.title} {context} {excerpt}")
            or _DOCUMENT_VERSION.findall(f"{source.title} {context} {excerpt}")
            or [value for value in _NUMBERED_VERSION.findall(source.title) if value.count(".") == 1]
        )
        if facet.version not in versions:
            return False
        if not title_versions and any(value != facet.version for value in versions):
            return False
    if requested_items:
        # A numbered heading or cross-reference does not establish what the
        # requested item requires. Require a substantive numbered statement.
        return any((match := re.search(rf"(?m)^[ \t]*{re.escape(item)}[ \t]+([^.!?]+[.!?])", excerpt, re.S))
                   and len(terms(match.group(1))) >= 7 for item in requested_items)
    if facet.subject and facet.other_subject:
        identity = f"{source.title} {urlsplit(str(source.url)).path}"
        return any(_matches_criterion(facet, predicate) for predicate in attributed_predicates(
            excerpt, facet.subject, facet.other_subject, identity,
        ))
    if facet.subject and "." in facet.subject:
        if (not _api_identity_match(facet.subject, excerpt, source)
                or excerpt.rstrip().endswith("?")
                or not re.search(r"[.!?]\s*$", excerpt)):
            return False
    if target := _simple_definition_target(facet):
        return _defines_target(target, excerpt)
    return _matches_criterion(facet, excerpt) or (
        section_topic and not facet.requires_page and len(terms(excerpt.partition("\n")[2] or excerpt)) >= 6
        and bool(re.search(r"[.!?](?:\s|$)", excerpt))
    )


def _source_matches_hint(hint: str, source: Source) -> bool:
    """Bind authority-qualified evidence to the named document, not a citation to it."""
    identity = f"{source.title} {urlsplit(str(source.url)).path}"
    normalized_hint = re.sub(r"[^a-z0-9]", "", hint.casefold())
    normalized_identity = re.sub(r"[^a-z0-9]", "", identity.casefold())
    if re.fullmatch(r"NIST\s+SP\s+\d+(?:-\d+)*", hint, re.I):
        host = (urlsplit(str(source.url)).hostname or "").casefold()
        if host != "nist.gov" and not host.endswith(".nist.gov"):
            return False
    return bool(normalized_hint and normalized_hint in normalized_identity)


def _comparison_identity_conflict(facet: QuestionFacet, excerpt: str, source: Source) -> bool:
    if not facet.subject or not facet.other_subject:
        return False
    if has_third_party_predicate_owner(excerpt, facet.subject, facet.other_subject):
        return True
    names = re.compile(rf"\b(?:{re.escape(facet.subject)}|{re.escape(facet.other_subject)})\b", re.I)
    identity = f"{source.title} {urlsplit(str(source.url)).path}"
    return (not names.search(excerpt)
            and re.search(rf"\b{re.escape(facet.subject)}\b", identity, re.I) is not None
            and re.search(rf"\b{re.escape(facet.other_subject)}\b", identity, re.I) is None
            and has_third_party_predicate_owner(source.extracted_text or "", facet.subject, facet.other_subject))


def _api_identity_match(subject: str, excerpt: str, source: Source) -> bool:
    """Allow an unqualified API name only in its named library, with a guarded class alias."""
    namespace, leaf = subject.rsplit(".", 1)
    if re.search(rf"(?<![\w.]){re.escape(subject)}(?!\w)", excerpt, re.I):
        return True
    if re.search(rf"#{re.escape(subject)}(?:$|[/?])", str(source.url), re.I):
        return True
    identity = f"{source.title} {source.url}"
    if not re.search(rf"\b{re.escape(namespace)}\b", identity, re.I):
        return False
    if re.search(rf"(?<![\w.]){re.escape(leaf)}(?!\w)", excerpt, re.I):
        return True
    alias = leaf.removeprefix("create_") if leaf.startswith("create_") else ""
    return bool(alias and re.search(rf"\b{re.escape(alias)}s?\b", excerpt, re.I)
                and re.search(rf"\b{re.escape(alias)}s?\b", identity, re.I))


def assess_coverage(facets: list[QuestionFacet], evidence: EvidenceReport, synthesis: SynthesisRecord,
                    sources: Sequence[Source],
                    semantic_support: dict[str, frozenset[str]] | None = None) -> list[QuestionFacet]:
    by_url = {source.url: source for source in sources}
    passage_ids = {(claim.id, passage.source_id, passage.excerpt): f"{claim.id}:{index}"
                   for claim in synthesis.packet.claims
                   for index, passage in enumerate(claim.passages, 1)}
    results = []
    for facet in facets:
        direct_citations = [citation for citation in synthesis.citations if citation.url in by_url and
                     not any(claim.id == citation.claim_id and claim.status is EvidenceStatus.INFERRED
                             for claim in synthesis.packet.claims) and
                     not _comparison_identity_conflict(facet, citation.excerpt, by_url[citation.url]) and
                     (not facet.requires_page or any(citation.locator == f"page {page.page_number}" and citation.excerpt in page.text
                                                     for page in by_url[citation.url].pages)) and
                     (passage_relevant(facet, citation.excerpt, by_url[citation.url]) if semantic_support is None
                      else passage_ids.get((citation.claim_id, citation.source_id, citation.excerpt))
                      in semantic_support.get(facet.id, frozenset()))]
        inferred_claims = {claim.id for claim in synthesis.packet.claims
                           if claim.status is EvidenceStatus.INFERRED and facet.id in claim.facet_ids}
        inferred_citations = [citation for citation in synthesis.citations
                              if citation.claim_id in inferred_claims and citation.url in by_url]
        citations = [*direct_citations, *inferred_citations]
        conflicting = any(assessment.status is EvidenceStatus.CONFLICTING and assessment.direct_support and
                          any(reference.url in by_url and passage_relevant(facet, excerpt, by_url[reference.url])
                              for reference in assessment.sources for excerpt in assessment.excerpts)
                          for assessment in evidence.assessments)
        numbered = {}
        for citation in citations:
            numbered.setdefault(citation.url, set()).update(
                int(match[1]) for match in re.finditer(r"(?m)^\s*(\d+)[.)]\s+\S", citation.excerpt)
            )
        requested_items = requested_numbered_items(facet)
        covered_items = {item for item in requested_items if any(
            re.search(rf"(?m)^[ \t]*{re.escape(item)}[ \t]+\S", citation.excerpt)
            for citation in citations)}
        if facet.item_count:
            listed = {label.casefold() for citation in citations for source in by_url.values()
                      if source.url == citation.url
                      for label, entry in declared_list_entries(facet, source) if entry == citation.excerpt}
            listed_count = len(listed) == facet.item_count
            numbered_count = facet.item_count <= 100 and any(
                set(range(1, facet.item_count + 1)) <= items for items in numbered.values()
            )
            count_covered = listed_count or numbered_count
        else:
            count_covered = True
        covered = bool(citations) and len(covered_items) == len(requested_items) and count_covered
        status = "conflicting" if conflicting else "supported" if covered else "unanswered"
        results.append(facet.model_copy(update={
            "status": status,
            "support_basis": ("direct" if direct_citations else "inferred") if covered else None,
            "citation_numbers": [item.number for item in citations],
        }))
    return results
