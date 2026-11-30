import ipaddress
import math
import socket
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from email.message import Message

import httpx2
from protego import Protego
from pydantic import HttpUrl

from app.models.source import Source
from app.web.extract import extract_html
from app.web.pdf import extract_pdf

_CRAWLER = "WebResearchAgent"
_HTML_TYPES = {"text/html", "application/xhtml+xml"}
_DOCUMENT_TYPES = _HTML_TYPES | {"application/pdf"}
_REDIRECTS = {301, 302, 303, 307, 308}
_ROBOTS_BYTES = 512_000
_PDF_BYTES = 10_000_000
_PUBLIC_IPV6 = ipaddress.IPv6Network("2000::/3")
_IPV6_TRANSITION = (
    ipaddress.IPv6Network("2001::/32"),
    ipaddress.IPv6Network("2002::/16"),
)


class WebpageFetchError(RuntimeError):
    """A sanitized retrieval failure with a programmatic code."""

    def __init__(self, code: str, message: str, status_code: int | None = None) -> None:
        self.code = code
        self.status_code = status_code
        super().__init__(message)


@dataclass(frozen=True)
class _Response:
    status: int
    location: str | None = None
    body: bytes = b""
    content_type: str = ""
    encoding: str | None = None


def _parse_url(value: str | HttpUrl | httpx2.URL) -> httpx2.URL:
    try:
        url = httpx2.URL(str(value)).copy_with(fragment=None)
        HttpUrl(str(url))
    except (ValueError, httpx2.InvalidURL):
        raise WebpageFetchError("invalid_url", "A valid HTTP or HTTPS URL is required.") from None
    if url.userinfo or not url.host or "%" in url.host or url.port not in (None, 80, 443):
        raise WebpageFetchError("unsafe_url", "URL credentials and this destination are disallowed.")
    return url


def _is_public(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if not address.is_global or address.is_multicast:
        return False
    if isinstance(address, ipaddress.IPv6Address):
        return address in _PUBLIC_IPV6 and not any(address in net for net in _IPV6_TRANSITION)
    return True


def _public_addresses(url: httpx2.URL) -> list[str]:
    try:
        addresses = [ipaddress.ip_address(url.host)]
    except ValueError:
        try:
            records = socket.getaddrinfo(url.raw_host.decode("ascii"), None, type=socket.SOCK_STREAM)
            addresses = list(dict.fromkeys(ipaddress.ip_address(record[4][0]) for record in records))
        except (OSError, ValueError):
            raise WebpageFetchError("dns", "Could not resolve the destination.") from None
    if not addresses or any(not _is_public(address) for address in addresses):
        raise WebpageFetchError("unsafe_url", "The destination does not resolve exclusively to public IP addresses.")
    return [str(address) for address in addresses]


def _remaining(deadline: float) -> float:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise WebpageFetchError("timeout", "Webpage retrieval exceeded its time limit.")
    return remaining


def _redirect(url: httpx2.URL, location: str | None) -> httpx2.URL:
    if not location:
        raise WebpageFetchError("redirect", "The redirect did not include a destination.")
    try:
        target = _parse_url(url.join(location))
    except httpx2.InvalidURL:
        raise WebpageFetchError("invalid_url", "The redirect destination was invalid.") from None
    if url.scheme == "https" and target.scheme != "https":
        raise WebpageFetchError("unsafe_url", "An HTTPS-to-HTTP redirect was disallowed.")
    return target


class WebpageFetcher:
    """Retrieve one public HTML page, following its site's robots policy."""

    def __init__(
        self,
        *,
        timeout: float = 20.0,
        max_bytes: int = 2_000_000,
        max_redirects: int = 5,
        transport: httpx2.BaseTransport | None = None,
    ) -> None:
        if not math.isfinite(timeout) or timeout <= 0 or max_bytes < 1 or max_redirects < 0:
            raise ValueError("Expected a positive timeout and byte limit, and a nonnegative redirect limit.")
        self._timeout = timeout
        self._max_bytes = max_bytes
        self._max_redirects = max_redirects
        self._transport = transport

    def fetch(self, url: str | HttpUrl, *, timeout_seconds: float | None = None) -> Source:
        """Fetch and extract a webpage, or raise WebpageFetchError."""
        target = _parse_url(url)
        deadline = time.monotonic() + min(self._timeout, timeout_seconds or self._timeout)
        policies: dict[tuple[str, bytes], Protego] = {}
        last_response: dict[tuple[str, bytes], float] = {}
        for hop in range(self._max_redirects + 1):
            origin = (target.scheme, target.netloc)
            if origin not in policies:
                policies[origin] = self._robots_policy(target, deadline)
                last_response[origin] = time.monotonic()
            policy = policies[origin]
            if not policy.can_fetch(str(target), _CRAWLER):
                raise WebpageFetchError("robots_denied", "The site's robots policy disallows this page.")
            self._respect_crawl_interval(policy, last_response[origin], deadline)

            response = self._request(target, deadline, robots=False)
            last_response[origin] = time.monotonic()
            if response.status in _REDIRECTS:
                if hop == self._max_redirects:
                    raise WebpageFetchError("redirect", "The webpage exceeded the redirect limit.")
                target = _redirect(target, response.location)
                continue
            if response.status != 200:
                code = "rate_limited" if response.status == 429 else "http_status"
                raise WebpageFetchError(code, f"Webpage returned HTTP {response.status}.", response.status)

            try:
                source = extract_pdf(response.body, target, datetime.now(UTC)) if response.content_type == "application/pdf" else extract_html(
                    response.body, target, response.content_type, datetime.now(UTC), response.encoding,
                )
            except (ValueError, LookupError, RecursionError, Exception) as error:
                if response.content_type == "application/pdf":
                    raise WebpageFetchError("unsupported_content", "The PDF could not be extracted.") from None
                raise WebpageFetchError("malformed_html", "The webpage could not be parsed.") from None
            if source is None:
                raise WebpageFetchError("empty_content", "The webpage contained no extractable text.")
            _remaining(deadline)
            return source
        raise AssertionError("Redirect loop must return or raise.")

    @staticmethod
    def _respect_crawl_interval(policy: Protego, last_response: float, deadline: float) -> None:
        rate = policy.request_rate(_CRAWLER)
        rate_interval = rate.seconds / rate.requests if rate and rate.requests > 0 else 0
        interval = max(policy.crawl_delay(_CRAWLER) or 0, rate_interval)
        if interval == 0:
            return
        wait = last_response + interval - time.monotonic()
        if wait >= _remaining(deadline):
            raise WebpageFetchError("crawl_delay", "The site's crawl interval exceeds the remaining time budget.")
        if wait > 0:
            time.sleep(wait)

    def _robots_policy(self, url: httpx2.URL, deadline: float) -> Protego:
        target = url.copy_with(path="/robots.txt", query=None)
        for hop in range(6):
            response = self._request(target, deadline, robots=True)
            if response.status in (404, 410):
                return Protego.parse("")
            if response.status == 200:
                try:
                    return Protego.parse(response.body.decode("utf-8-sig"))
                except (UnicodeError, ValueError):
                    raise WebpageFetchError("robots_unavailable", "The site's robots policy was malformed.") from None
            if response.status not in _REDIRECTS:
                code = "rate_limited" if response.status == 429 else "robots_unavailable"
                raise WebpageFetchError(code, f"Robots policy returned HTTP {response.status}.", response.status)
            if hop == 5:
                break
            target = _redirect(target, response.location)
        raise WebpageFetchError("redirect", "The robots policy exceeded the redirect limit.")

    def _request(self, target: httpx2.URL, deadline: float, *, robots: bool) -> _Response:
        _remaining(deadline)
        addresses = _public_addresses(target)
        headers = {
            "Host": target.netloc.decode("ascii"),
            "User-Agent": f"{_CRAWLER}/0.1 (research webpage retrieval)",
            "Accept": "text/plain" if robots else "text/html, application/xhtml+xml, application/pdf",
            "Accept-Encoding": "identity",
        }
        for address in addresses:
            # Pin the connection to the verified IP. Retain the origin identity for
            # HTTP and TLS. A fresh client avoids cross-origin connection and cookie reuse.
            pinned = target.copy_with(host=address)
            try:
                with httpx2.Client(
                    transport=self._transport, trust_env=False, follow_redirects=False,
                ) as client, client.stream(
                    "GET", pinned, headers=headers, timeout=_remaining(deadline),
                    extensions={"sni_hostname": target.raw_host.decode("ascii")},
                ) as response:
                    return self._read(response, deadline, robots=robots)
            except httpx2.ConnectError:
                continue
            except httpx2.TimeoutException:
                raise WebpageFetchError("timeout", "Webpage retrieval timed out.") from None
            except httpx2.RequestError:
                raise WebpageFetchError("network", "Webpage retrieval failed due to a network error.") from None
        raise WebpageFetchError("network", "Could not connect to the destination.")

    def _read(self, response: httpx2.Response, deadline: float, *, robots: bool) -> _Response:
        _remaining(deadline)
        if response.status_code != 200:
            return _Response(response.status_code, response.headers.get("location"))

        content_type = Message()
        content_type["Content-Type"] = response.headers.get("content-type", "")
        media_type = content_type.get_content_type()
        if robots and media_type != "text/plain":
            raise WebpageFetchError("robots_unavailable", "The site's robots policy was not plain text.")
        if not robots and media_type not in _DOCUMENT_TYPES:
            raise WebpageFetchError("unsupported_content", "The response did not contain supported HTML or PDF content.")
        if response.headers.get("content-encoding", "identity").lower().strip() != "identity":
            raise WebpageFetchError("unsupported_encoding", "The server returned an unsupported content encoding.")

        limit = _ROBOTS_BYTES if robots else (_PDF_BYTES if media_type == "application/pdf" else self._max_bytes)
        size = response.headers.get("content-length", "")
        if size.isascii() and size.isdecimal():
            digits = size.lstrip("0") or "0"
            if len(digits) > len(str(limit)) or int(digits) > limit:
                raise WebpageFetchError("too_large", "The response exceeded its byte limit.")
        body = bytearray()
        for chunk in response.iter_raw():
            _remaining(deadline)
            if len(body) + len(chunk) > limit:
                raise WebpageFetchError("too_large", "The response exceeded its byte limit.")
            body.extend(chunk)
        return _Response(
            response.status_code, body=bytes(body), content_type=media_type,
            encoding=content_type.get_content_charset(),
        )
