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
_BLOCKS = {
    "article", "blockquote", "br", "dd", "div", "dl", "dt", "figure",
    "figcaption", "h1", "h2", "h3", "h4", "h5", "h6", "hr", "li", "main",
    "ol", "p", "pre", "section", "table", "tr", "ul",
}
_LINK_CHROME = _EXCLUDED | {"header"}
_SITE_LINK = re.compile(r"(?:^|/)(?:about|account|auth|careers|community|contact|footer|home|login|logout|privacy|register|signup|terms)(?:[/._-]|$)", re.I)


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
            if node.name in _EXCLUDED or node.has_attr("hidden") or node.get("aria-hidden") == "true":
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
    links: list[DiscoveredLink] = []
    seen: set[str] = set()
    for anchor in body.find_all("a", href=True):
        if any(parent.name in _LINK_CHROME or parent.get("role") in {"navigation", "banner", "contentinfo"}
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
            if normalized in seen or normalized == str(url):
                continue
            title_text = " ".join(anchor.get_text(" ", strip=True).split()) or normalized
            seen.add(normalized)
            links.append(DiscoveredLink(url=normalized, title=title_text[:200]))
            if len(links) >= 32:
                break
        except (ValueError, httpx2.InvalidURL):
            continue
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
