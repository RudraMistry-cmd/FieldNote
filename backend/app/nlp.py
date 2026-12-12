"""Lightweight local-first NLP utilities for query matching, BM25 ranking, and deduplication."""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Sequence

_WORD_RE = re.compile(r"[a-z0-9]+")
_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "for", "from",
    "how", "in", "is", "it", "of", "on", "or", "that", "the", "their", "this",
    "to", "was", "were", "what", "when", "where", "which", "who", "why", "with",
})


def stem_token(word: str) -> str:
    """Apply lightweight English morphological suffix normalization."""
    token = word.casefold().strip()
    if len(token) <= 3 or token.isdigit():
        return token
    if token.endswith("ies") and len(token) > 4:
        return token[:-3] + "y"
    if token.endswith("sses") and len(token) > 5:
        return token[:-2]
    if token.endswith("s") and not token.endswith(("ss", "us", "is")) and len(token) > 3:
        token = token[:-1]
    for suffix, min_len in (("ingly", 7), ("edly", 6), ("ation", 7), ("ment", 6), ("ing", 5), ("ed", 4)):
        if token.endswith(suffix) and len(token) >= min_len:
            stem = token[: -len(suffix)]
            if len(stem) >= 3 and stem[-1] == stem[-2]:
                stem = stem[:-1]
            return stem
    if token.endswith("e") and len(token) > 4 and token[-2] not in "aeiou":
        return token[:-1]
    return token


def stemmed_tokens(text: str) -> list[str]:
    """Tokenize text into normalized, stemmed non-stopword terms."""
    return [
        stem_token(match)
        for match in _WORD_RE.findall(text.casefold())
        if match not in _STOPWORDS and len(match) > 1
    ]


def bm25_scores(query: str, documents: Sequence[str], *, k1: float = 1.5, b: float = 0.75) -> list[float]:
    """Compute Okapi BM25 relevance scores over stemmed tokens for candidate passages."""
    if not documents:
        return []
    query_terms = stemmed_tokens(query)
    if not query_terms:
        return [0.0] * len(documents)

    doc_tokens = [stemmed_tokens(doc) for doc in documents]
    doc_freqs: Counter[str] = Counter()
    for tokens in doc_tokens:
        doc_freqs.update(set(tokens))

    n_docs = len(documents)
    avgdl = sum(len(tokens) for tokens in doc_tokens) / max(1, n_docs)
    if avgdl <= 0:
        return [0.0] * n_docs

    scores: list[float] = []
    for tokens in doc_tokens:
        tf = Counter(tokens)
        dl = len(tokens)
        score = 0.0
        for term in query_terms:
            freq = tf.get(term, 0)
            if freq == 0:
                continue
            df = doc_freqs.get(term, 0)
            idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
            denom = freq + k1 * (1.0 - b + b * (dl / avgdl))
            score += idf * ((freq * (k1 + 1.0)) / max(1e-9, denom))
        scores.append(score)
    return scores


def jaccard_similarity(first: str, second: str) -> float:
    """Return stemmed-token Jaccard similarity in [0.0, 1.0] for near-duplicate filtering."""
    set_a = set(stemmed_tokens(first))
    set_b = set(stemmed_tokens(second))
    if not set_a or not set_b:
        return 0.0
    return len(set_a & set_b) / len(set_a | set_b)


def extract_keyphrases(text: str, limit: int = 8) -> list[str]:
    """Extract top technical/noun-phrase bigrams and unigrams by frequency."""
    tokens = [
        match
        for match in _WORD_RE.findall(text.casefold())
        if match not in _STOPWORDS and len(match) > 2 and not match.isdigit()
    ]
    if not tokens:
        return []
    bigrams = Counter(f"{tokens[i]} {tokens[i + 1]}" for i in range(len(tokens) - 1))
    unigrams = Counter(tokens)
    ranked: list[str] = []
    for phrase, count in bigrams.most_common(limit):
        if count >= 2:
            ranked.append(phrase)
    for word, _ in unigrams.most_common(limit * 2):
        if word not in ranked and not any(word in phrase.split() for phrase in ranked):
            ranked.append(word)
        if len(ranked) >= limit:
            break
    return ranked[:limit]
