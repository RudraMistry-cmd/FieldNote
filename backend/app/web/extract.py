from datetime import datetime
import re

import httpx2
from bs4 import BeautifulSoup, NavigableString, Tag
from pydantic import HttpUrl

from app.models.source import DiscoveredLink, Source

_EXCLUDED = {
    "aside", "footer", "form", "head", "iframe", "nav", "noscript", "script",
    "style", "svg", "template",
}
_EXCLUDED_ROLES = {"alertdialog", "banner", "complementary", "contentinfo", "dialog", "navigation", "search"}
_BOILERPLATE_HINT = re.compile(
    r"(?:^|[\s_-])(?:cookie|consent|gdpr|newsletter|promo|signup|subscribe|topbar|navbar|breadcrumbs?)(?:$|[\s_-])",
    re.I,
)
_BLOCKS = {
    "article", "blockquote", "br", "dd", "div", "dl", "dt", "figure",
    "figcaption", "h1", "h2", "h3", "h4", "h5", "h6", "hr", "li", "main",
    "ol", "p", "pre", "section", "table", "tr", "ul",
}
_LINK_CHROME = _EXCLUDED | {"header"}
_SITE_LINK = re.compile(r"(?:^|/)(?:about|account|auth|careers|community|contact|footer|home|login|logout|privacy|register|signup|terms)(?:[/._-]|$)", re.I)
_GENERIC_LINK_WORDS = {"click", "details", "here", "learn", "more", "next", "previous", "read", "view"}


def _link_priority(anchor: Tag, label: str) -> tuple[int, int]:
    """Prefer descriptive links in article content before the 32-link limit."""
    words = re.findall(r"[a-z0-9]{3,}", label.lower())
    informative = sum(word not in _GENERIC_LINK_WORDS for word in words)
    return (int(anchor.find_parent(("main", "article")) is not None), min(informative, 8))


def _is_boilerplate(node: Tag) -> bool:
    role = node.get("role")
    if isinstance(role, str) and role.casefold() in _EXCLUDED_ROLES:
        return True
    if node.name in {"body", "main", "article"}:
        return False
    classes = node.get("class", [])
    class_text = " ".join(classes) if isinstance(classes, list) else str(classes or "")
    hint = f"{class_text} {node.get('id') or ''}"
    return bool(hint.strip() and _BOILERPLATE_HINT.search(hint))


def _reading_text(root: Tag) -> str:
    fragments: list[str] = []
    pending = [(iter((root,)), "")]
    while pending:
        children, end = pending[-1]
        node = next(children, None)
        if node is None:
            fragments.append(end)
            pending.pop()
        elif isinstance(node, Tag):
            if (node.name in _EXCLUDED or _is_boilerplate(node) or node.has_attr("hidden")
                    or node.get("aria-hidden") == "true"):
                continue
            boundary = "\n\n" if node.name in _BLOCKS else " " if node.name in {"td", "th"} else ""
            fragments.append(boundary)
            pending.append((iter(node.children), boundary))
        elif type(node) is NavigableString:
            fragments.append(str(node).replace("\r", " ").replace("\n", " "))
    paragraphs = (" ".join(part.split()) for part in "".join(fragments).split("\n\n"))
    return "\n\n".join(part for part in paragraphs if part)


def _canonical_url(document: BeautifulSoup, url: httpx2.URL) -> HttpUrl | None:
    canonical = document.find("link", rel="canonical")
    href = canonical.get("href") if canonical else None
    if not isinstance(href, str) or not href.strip():
        return None
    try:
        target = url.join(href).copy_with(fragment=None)
        if (target.scheme, target.netloc) == (url.scheme, url.netloc) and not target.userinfo:
            return HttpUrl(str(target))
    except (ValueError, httpx2.InvalidURL):
        pass
    return None


def extract_html(
    html: bytes,
    url: httpx2.URL,
    content_type: str,
    retrieved_at: datetime,
    encoding: str | None,
) -> Source | None:
    """Extract plain text and source metadata from a bounded HTML response."""
    document = BeautifulSoup(html, "html.parser", from_encoding=encoding)
    body = document.body if document.body is not None else document
    main = body.find("main") or body.find("article")
    text = _reading_text(main) if main is not None else ""
    if not text:
        text = _reading_text(body)
    if not text:
        return None

    title = ""
    for element in (document.title, body.find("h1")):
        if element is not None:
            title = " ".join(element.get_text().split())
            if title:
                break
    description = document.find("meta", attrs={"name": "description"})
    snippet = description.get("content") if description is not None else None
    candidates: dict[str, tuple[tuple[int, int], int, str]] = {}
    position = 0
    for anchor in body.find_all("a", href=True):
        if any(parent.name in _LINK_CHROME or _is_boilerplate(parent)
               or parent.has_attr("hidden") or parent.get("aria-hidden") == "true"
               for parent in (anchor, *anchor.parents) if isinstance(parent, Tag)):
            continue
        href = anchor.get("href")
        if not isinstance(href, str) or not href.strip():
            continue
        try:
            target = url.join(href).copy_with(fragment=None)
            if target.scheme not in {"http", "https"} or target.userinfo or target.path in {"", "/", "/index.html"} or _SITE_LINK.search(target.path):
                continue
            normalized = str(target)
            if normalized == str(url):
                continue
            label = " ".join(anchor.get_text(" ", strip=True).split())
            title_text = label or normalized
            priority = _link_priority(anchor, label)
            previous = candidates.get(normalized)
            if previous is None or priority > previous[0]:
                candidates[normalized] = (priority, position, title_text[:200])
            position += 1
        except (ValueError, httpx2.InvalidURL):
            continue
    # The fetcher caps HTML bytes, and Source caps links at 32. Selecting after
    # scanning avoids spending all slots on early, low-information anchors.
    ranked = sorted(candidates.items(), key=lambda item: (item[1][0], -item[1][1]), reverse=True)
    links = [DiscoveredLink(url=target, title=details[2])
             for target, details in ranked[:32]]
    return Source(
        url=str(url),
        title=title or url.host,
        snippet=(" ".join(snippet.split()) or None) if isinstance(snippet, str) else None,
        extracted_text=text,
        content_type=content_type,
        retrieved_at=retrieved_at,
        canonical_url=_canonical_url(document, url),
        discovered_links=links,
    )
