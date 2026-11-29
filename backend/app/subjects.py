"""Resolve and enforce the exact subject selected by a conversation user."""

import re
from dataclasses import dataclass
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

_WORD = re.compile(r"[^\W_]+(?:\.[^\W_]+)*(?:\+{1,2})?", re.UNICODE)
_VERSION = re.compile(r"v?\d+(?:\.\d+)*(?:[a-z]{1,3}|\+)?\Z", re.IGNORECASE)
_REFERENCE = re.compile(r"\b(this (?:device|product|model|version|release|company|organization)|its|it)\b", re.IGNORECASE)
_CORRECTION = re.compile(r"\b(?:actually|correction|i meant|switch to|change to|now tell me about)\b", re.IGNORECASE)
_COMPARISON = re.compile(r"\b(?:compare|compared|versus|vs|difference)\b", re.IGNORECASE)
_SWITCH_FROM = re.compile(r"\b(?:switch|change) from .+?\bto\s+(.+)", re.IGNORECASE)
_NAMED = re.compile(r'“([^”\n]{2,100})”|"([^"\n]{2,100})"')
_VARIANTS = {"pro", "max", "plus", "ultra", "mini", "lite", "super", "se", "fe", "ti", "xl", "gen", "edition"}
_LOWER_RELEASE = re.compile(
    r"\b(?P<family>[a-z][a-z0-9.-]{1,31})\s+(?P<version>v?\d{1,4}(?:\.\d+){0,3})\b"
    r"(?P<variants>(?:\s+(?:" + "|".join(sorted(_VARIANTS)) + r")\b)*)"
)
_LEADS = {"a", "an", "the", "what", "how", "which", "who", "when", "why", "where", "show",
          "list", "find", "compare", "tell", "give", "research", "now", "actually", "sorry", "i",
          "specs", "specifications", "please", "use", "instead", "vs", "versus", "and", "or", "information",
          "does", "do", "did", "is", "are", "can", "could", "will", "would", "was", "has", "have",
          "it", "its", "this", "correction", "switch", "change", "meant", "not", "question", "topic",
          "no", "yes", "ok", "thanks", "answer", "explain", "about"}


class ResearchSubject(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    label: str = Field(min_length=2, max_length=120)
    origin_message_id: UUID


@dataclass(frozen=True)
class SubjectResolution:
    active: tuple[ResearchSubject, ...]
    question: str
    selected: ResearchSubject | None = None
    clarification: str | None = None


def _tokens(text: str) -> tuple[str, ...]:
    return tuple(item.group().casefold() for item in _WORD.finditer(text))


def _positions(tokens: tuple[str, ...], target: tuple[str, ...]):
    if target:
        for index in range(len(tokens) - len(target) + 1):
            if tokens[index:index + len(target)] == target:
                yield index


def _version(tokens: tuple[str, ...]) -> int | None:
    return next((index for index, token in enumerate(tokens) if index and _VERSION.fullmatch(token)), None)


def _alias(target: tuple[str, ...]) -> tuple[str, ...]:
    index = _version(target)
    return target[index - 1:] if index is not None else target


def _identity_end(tokens: tuple[str, ...], end: int) -> bool:
    return end >= len(tokens) or tokens[end] not in _VARIANTS


def mentions_subject(text: str, subject: ResearchSubject, *, exact_name: bool = False) -> bool:
    target = _tokens(subject.label)
    tokens = _tokens(text)
    signatures = (target,) if exact_name else (target, _alias(target))
    return any(_identity_end(tokens, index + len(signature))
               for signature in signatures for index in _positions(tokens, signature))


def mentions_other_version(text: str, subject: ResearchSubject) -> bool:
    target = _alias(_tokens(subject.label))
    if _version(target) != 1:
        return False
    tokens = _tokens(text)
    for index in _positions(tokens, target[:1]):
        start = index + 1
        if start >= len(tokens) or not _VERSION.fullmatch(tokens[start]):
            continue
        if tokens[index:index + len(target)] != target or not _identity_end(tokens, index + len(target)):
            # A family followed by no variant (for example “GT 30”) is
            # incomplete and cannot establish that it is the Pro variant.
            return True
    return False


def valid_subject_query(query: str, subject: ResearchSubject) -> bool:
    return mentions_subject(query, subject, exact_name=True) and not mentions_other_version(query, subject)


def subject_queries(queries: tuple[str, ...], question: str, subject: ResearchSubject) -> tuple[str, ...]:
    approved = tuple(query for query in queries if valid_subject_query(query, subject))
    if approved:
        return approved
    # Never recycle words from a rejected query. Preserve the exact label and
    # build the replacement solely from the resolved user question.
    terms = re.sub(r"https?://\S+", "", question)
    fallback = " ".join(f"{subject.label} {terms}".split())[:240].rstrip()
    return (fallback,) if valid_subject_query(fallback, subject) else ()


def source_matches_subject(title: str, url: str, text: str, subject: ResearchSubject) -> bool:
    identity = f"{title} {url}"
    clearly_target = mentions_subject(identity, subject)
    if mentions_other_version(identity, subject) and not clearly_target:
        return False
    return clearly_target or mentions_subject(text, subject)


def passage_matches_subject(text: str, *, source_title: str, source_url: str,
                            source_text: str, subject: ResearchSubject) -> bool:
    if mentions_other_version(text, subject):
        return False
    if mentions_subject(text, subject):
        return True
    # A passage may omit the label on a single-subject page with an explicit
    # title/URL. On a mixed page require the specific label in the passage.
    identity = f"{source_title} {source_url}"
    return (mentions_subject(identity, subject)
            and not mentions_other_version(f"{identity}\n{source_text}", subject))


def _labels(text: str) -> tuple[str, ...]:
    cleaned = re.sub(r"https?://\S+", " ", text)
    candidates = [match.group(1) or match.group(2) for match in _NAMED.finditer(cleaned)]
    spans: list[re.Match[str]] = []

    def flush() -> None:
        if not spans:
            return
        start, end = spans[0].start(), spans[-1].end()
        value = cleaned[start:end].strip()
        tokens = _tokens(value)
        if tokens and not _VERSION.fullmatch(tokens[0]) and 2 <= len(value) <= 120:
            candidates.append(value)
        spans.clear()

    for item in _WORD.finditer(cleaned):
        token = item.group()
        capitalized = any(char.isupper() for char in token) and token[0].isalpha()
        eligible = (capitalized or (spans and (_VERSION.fullmatch(token) or token.casefold() in _VARIANTS)))
        previous = spans[-1] if spans else None
        if previous and not re.fullmatch(r"[\s-]*", cleaned[previous.end():item.start()]):
            flush()
        if token.casefold() in _LEADS or not eligible:
            flush()
        else:
            spans.append(item)
    flush()
    if not any(_version(_tokens(value)) is not None for value in candidates):
        for match in _LOWER_RELEASE.finditer(cleaned):
            family, version, variants = match.group("family", "version", "variants")
            if family in _LEADS | {"version", "release", "number", "supports"}:
                continue
            if not variants and "." not in family and "." not in version and not version.startswith("v"):
                continue
            label = match.group()
            if variants:
                prefix = re.search(r"\b([a-z][a-z0-9-]+)\s+$", cleaned[:match.start()])
                if prefix and prefix[1] not in _LEADS:
                    label = cleaned[prefix.start():match.end()]
            candidates.append(label)
    unique = dict.fromkeys(value.strip() for value in candidates if value.strip() and len(value) <= 120)
    if any(_version(_tokens(value)) is not None for value in unique):
        # Keep multiple versioned alternatives, without mistaking all-caps
        # specification terms such as CPU or RAM for competing subjects.
        return tuple(value for value in unique if _version(_tokens(value)) is not None)[:4]
    return tuple(unique)[:4]


def _qualify(label: str, active: tuple[ResearchSubject, ...]) -> str:
    tokens = _tokens(label)
    if _version(tokens) != 1:
        return label
    prefixes = set()
    for previous in active:
        prior = _tokens(previous.label)
        version = _version(prior)
        if version and version > 1 and prior[version - 1] == tokens[0]:
            words = list(_WORD.finditer(previous.label))
            prefixes.add(previous.label[:words[version - 1].start()])
    return next(iter(prefixes)) + label if len(prefixes) == 1 else label


def resolve_subject(text: str, user_id: UUID, active: tuple[ResearchSubject, ...]) -> SubjectResolution:
    switch = _SWITCH_FROM.search(text)
    correction = _CORRECTION.search(text)
    if switch:
        corrected_text = f"Research {switch[1]}"
    else:
        separator = r"\s+not\b|,\s*not\b|\binstead of\b" if correction else r",\s*not\b|\binstead of\b"
        corrected_text = re.split(separator, text, maxsplit=1, flags=re.IGNORECASE)[0].rstrip(", ")
    explicit = _labels(corrected_text)
    reference = _REFERENCE.search(text)
    if active and reference and not (correction or switch) and not _labels(text[:reference.start()]):
        if len(active) > 1:
            options = " or ".join(subject.label for subject in active)
            return SubjectResolution(active, text, clarification=f"Which subject do you mean: {options}?")
        subject = active[0]
        question = _replace_reference(text, subject)
        if explicit and _COMPARISON.search(text):
            alternatives = tuple(ResearchSubject(label=_qualify(label, active), origin_message_id=user_id)
                                 for label in explicit if _tokens(_qualify(label, active)) != _tokens(subject.label))
            if alternatives:
                return SubjectResolution((*active, *alternatives)[:4], question)
        return SubjectResolution(active, question, subject)
    if explicit:
        subjects = tuple(ResearchSubject(label=_qualify(label, active), origin_message_id=user_id) for label in explicit)
        if len(subjects) == 1:
            selected = subjects[0]
            label = explicit[0]
            question = corrected_text if selected.label == label else corrected_text.replace(label, selected.label, 1)
            return SubjectResolution(subjects, question, selected)
        return SubjectResolution(subjects, text)
    if not reference:
        return SubjectResolution(active, text)
    if len(active) > 1:
        options = " or ".join(subject.label for subject in active)
        return SubjectResolution(active, text, clarification=f"Which subject do you mean: {options}?")
    if len(active) == 1:
        subject = active[0]
        return SubjectResolution(active, _replace_reference(text, subject), subject)
    return SubjectResolution(active, text)


def _replace_reference(text: str, subject: ResearchSubject) -> str:
    return _REFERENCE.sub(lambda match: subject.label + ("’s" if match[0].casefold() == "its" else ""), text)
