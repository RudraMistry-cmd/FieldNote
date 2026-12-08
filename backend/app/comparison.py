"""Attribute exact comparison prose to the subject that owns its predicate."""

import re
from collections.abc import Iterator

_WORD = re.compile(r"[\w]+")
_BREAK = re.compile(r"(?<=[.!?])\s+(?=[A-Z]|[a-z_]+\.)|\n\s*\n|;\s+")
_CONTRAST = re.compile(r",?\s+\b(?:whereas|while|but|and)\s+", re.I)
_PREDICATE = re.compile(
    r"\b(?:is|are|was|were|has|have|had|can|cannot|could|may|must|shall|will|would|does|do|did|"
    r"(?:allow|avoid|block|depend|enable|include|offer|permit|provide|require|support|use|"
    r"retain|contain|represent|store|arrange|define|operate|limit|serialize|copy|inherit|"
    r"run|start|install|configure|maintain|handle|perform|write|read|accept|return|preserve)"
    r"(?:s|es)?|copies|starts|takes)\b",
    re.I,
)
_INTRODUCTION = re.compile(r"^(?:(?:the|a|an|both|only|each)\s+)*$", re.I)
_REFERENCE = re.compile(r"^(?:it|they|these|those|the former|the latter)\b", re.I)
_COLLAPSED_COLUMNS = re.compile(r"\b\d+(?:\.\d+)?\s*(?P<unit>[a-z]{1,12})\s+\d+(?:\.\d+)?\s*(?P=unit)\b", re.I)
_TABLE_LABEL = re.compile(r"(?<![\w.])[A-Z][a-zA-Z-]+")
_MULTI_SCOPE = re.compile(r"\b(?:compare|comparison|versus|vs|convert\w*|migrat\w*)\b", re.I)
_UNRESOLVED = re.compile(
    r"\b(?:whether|unconfirmed|proposed to|planned to|would potentially|may eventually|"
    r"cannot verify|not yet known|lack(?:s|ing)? (?:of )?(?:evidence|documentation)|"
    r"no (?:evidence|documentation)|(?:is|are|was|were|be) (?:only )?"
    r"(?:mentioned|discussed|cited|referenced|considered))\b", re.I,
)
_NAMED_PREDICATE_OWNER = re.compile(
    r"(?:^|(?<=[.!?])\s+)(?P<owner>(?:[A-Z][a-z0-9]*[A-Z][\w.+-]*|[A-Z]{2,}[\w.+-]*|"
    r"[A-Z][a-z0-9]+(?:\s+[A-Z][a-z0-9]+)+))\s+"
    r"(?:is|are|has|have|needs|requires|uses|offers|supports|handles|permits|allows|provides)\b",
    re.M,
)
_MIXED_CASE_NAME = re.compile(r"\b[A-Z][a-z0-9]+[A-Z][A-Za-z0-9]*\b")


def _name(label: str, *, bare: bool = False) -> re.Pattern[str]:
    if label.casefold() == "postgresql":
        return re.compile(r"(?<!\w)postgres(?:ql)?(?!\w)", re.I)
    if re.fullmatch(r"[\w]+(?:\.[\w]+)+", label):
        return re.compile(r"(?<![\w.])" + re.escape(label) + r"(?![\w.])", re.I)
    words = _WORD.findall(label)
    parts = [re.escape(word) + ("s?" if i == len(words) - 1 and word.isalpha() and not word.lower().endswith("s")
                               else "") for i, word in enumerate(words)]
    boundary = r"[\w-]" if bare else r"\w"
    return re.compile(rf"(?<!{boundary})" + r"[ ._/-]+".join(parts) + rf"(?!{boundary})", re.I)


def unowned_named_predicate(excerpt: str, subject: str, other: str) -> bool:
    """A subject-specific page cannot own prose explicitly naming a different entity."""
    return (not _name(subject).search(excerpt) and not _name(other).search(excerpt)
            and has_third_party_predicate_owner(excerpt, subject, other))


def has_third_party_predicate_owner(text: str, subject: str, other: str) -> bool:
    return any(not _name(subject).fullmatch(match.group("owner"))
               and not _name(other).fullmatch(match.group("owner"))
               for match in _NAMED_PREDICATE_OWNER.finditer(text))


def _ambiguous_pronoun_paragraph(text: str, subject: str, other: str) -> bool:
    if _name(other).search(text) or has_third_party_predicate_owner(text, subject, other):
        return True
    if any(not _name(subject).fullmatch(match.group()) for match in _MIXED_CASE_NAME.finditer(text)):
        return True
    for match in re.finditer(rf"{_name(subject).pattern}\s+(?:and|&|or|versus|vs\.?)\s+([A-Z][\w-]+)", text, re.I):
        if not _name(subject).fullmatch(match.group(1)) and not _name(other).fullmatch(match.group(1)):
            return True
    for match in re.finditer(rf"(?i:{_name(subject).pattern})\s*,\s*(?:and\s+)?([A-Z][\w-]+)", text):
        if not _name(subject).fullmatch(match.group(1)) and not _name(other).fullmatch(match.group(1)):
            return True
    return False


def attributed_predicates(excerpt: str, subject: str, other: str, identity: str) -> Iterator[str]:
    """Keep predicate text only when a named subject, signature or source anchors it.

    Bare names inherit a leading qualifier only from the source identity or an
    explicit full mention in this excerpt. Numbers and API symbols remain exact.
    """
    target, rival = _name(subject), _name(other)
    patterns = []
    for label, full in ((subject, target), (other, rival)):
        words = _WORD.findall(label)
        qualifier = " ".join(words[:-1])
        if (" " in label and "." not in label and len(words) > 1
                and not any(word.isupper() or any(char.isdigit() for char in word) for word in words[1:])
                and not any(char.isdigit() for char in qualifier)
                and (_name(qualifier).search(identity) or full.search(excerpt))):
            patterns.append(re.compile(full.pattern + "|" + _name(words[-1], bare=True).pattern, re.I))
        else:
            patterns.append(full)
    target, rival = patterns
    # Flattened table cells have no retained column-to-subject relationship.
    # A title or a subject in the first cell cannot safely own the other cells.
    table_without_columns = (not re.search(r"[.!?]\s*$", excerpt.strip())
                             and len(_TABLE_LABEL.findall(excerpt)) >= 4)
    if target.pattern == rival.pattern or _COLLAPSED_COLUMNS.search(excerpt) or table_without_columns:
        return
    source_is_target = bool(target.search(identity) and not rival.search(identity) and not _MULTI_SCOPE.search(identity))
    if not target.search(excerpt) and not rival.search(excerpt) and source_is_target:
        if (not unowned_named_predicate(excerpt, subject, other)
                and len(_WORD.findall(subject)) == 1 and _PREDICATE.search(excerpt)
                and not _REFERENCE.match(excerpt.strip()) and not _UNRESOLVED.search(excerpt)):
            yield excerpt
        return

    signature = False
    for unit in _BREAK.split(excerpt):
        unit = unit.strip()
        if not unit:
            continue
        if rival.search(unit):
            signature = False
        own_signature = target.match(unit) or re.match(r"^(?:async\s+|class\s+|def\s+)+", unit)
        if own_signature and target.search(unit) and not rival.search(unit) and (
            re.match(r"^[^\n]+\([^\n]*\)\s*[¶:]?\s*$", unit) or target.fullmatch(unit.rstrip(":"))
        ):
            signature = True
            continue
        pieces = []
        end = len(unit)
        joins = list(_CONTRAST.finditer(unit))
        joins.extend(re.finditer(rf",\s*(?=(?:{target.pattern}|{rival.pattern}))", unit, re.I))
        for join in reversed(sorted(joins, key=lambda item: item.start())):
            if (start := (target.match(unit, join.end()) or rival.match(unit, join.end()))) and (
                (predicate := _PREDICATE.search(unit, start.end(), end))
                and len(_WORD.findall(unit[start.end():predicate.start()])) <= 4
            ):
                # A coordinated noun phrase such as “A and B both use” has
                # one shared predicate and must stay together.
                left_subject = target.search(unit, 0, join.start()) or rival.search(unit, 0, join.start())
                if left_subject and _PREDICATE.search(unit, left_subject.end(), join.start()):
                    pieces.append(unit[join.end():end])
                    end = join.start()
        for clause in [unit[:end], *reversed(pieces)]:
            if _UNRESOLVED.search(clause):
                continue
            if clause.lower().startswith(("unlike ", "compared with ")) and "," in clause:
                clause = clause.split(",", 1)[1].lstrip()
            first = target.search(clause)
            second = rival.search(clause)
            if not first:
                if signature and not second and _PREDICATE.search(clause):
                    yield clause
                continue
            if first.start() and not _INTRODUCTION.fullmatch(clause[:first.start()]):
                if not (second and re.fullmatch(r"(?:both\s+)?", clause[:second.start()], re.I)):
                    continue
            end = first.end()
            if second:
                a, b = sorted((first, second), key=lambda item: item.start())
                if a.end() > b.start() or not re.fullmatch(r"\s*(?:and|&)\s*", clause[a.end():b.start()], re.I):
                    continue
                end = b.end()
            tail = clause[end:].strip(" :\n")
            if tail and _PREDICATE.search(tail):
                yield tail
    # A singular pronoun can inherit only the immediately established subject
    # within this paragraph. A blank line, rival, third entity, or ambiguous
    # joint statement breaks the chain; the retained excerpt stays unchanged.
    for paragraph in re.split(r"\n\s*\n", excerpt):
        if _ambiguous_pronoun_paragraph(paragraph, subject, other):
            continue
        active = False
        for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])", paragraph):
            sentence = sentence.strip()
            if target.match(sentence) and not rival.search(sentence):
                active = True
            elif rival.match(sentence) or has_third_party_predicate_owner(sentence, subject, other):
                active = False
            elif re.match(r"It\s+", sentence) and active:
                tail = re.sub(r"^It\s+", "", sentence)
                if _PREDICATE.match(tail) and not _UNRESOLVED.search(tail):
                    yield tail
            else:
                active = False
