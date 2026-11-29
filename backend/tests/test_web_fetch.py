import socket
from io import BytesIO

import httpx2
import pytest
from pypdf import PdfWriter

from app.web import WebpageFetchError, WebpageFetcher

_PUBLIC_IP = "93.184.215.14"
_PAGE = """
<html>
  <head>
    <title>Research &amp; evidence</title>
    <meta name="description" content="A primary source">
    <link rel="canonical" href="/paper#part">
  </head>
  <body>
    <nav>Site navigation</nav>
    <main>
      <h1>Evidence</h1>
      <p>Data from <em>one study</em> supports this result.</p>
      <p><b>More</b> <i>evidence</i>.</p>
      <div hidden>Hidden text</div><script>Untrusted JS</script>
      <p>Second paragraph &amp; details.</p>
      <a href="/original">Original study</a>
    </main>
    <footer>Footer links</footer>
  </body>
</html>
"""


@pytest.fixture(autouse=True)
def public_dns(monkeypatch):
    def resolve(host, port, *, type):
        address = "127.0.0.1" if host == "internal.example" else _PUBLIC_IP
        return [(socket.AF_INET, type, 0, "", (address, 0))]

    monkeypatch.setattr(socket, "getaddrinfo", resolve)


def _response(status=200, text="", media_type="text/html", headers=None):
    return httpx2.Response(
        status,
        stream=httpx2.ByteStream(text.encode("utf-8")),
        headers={"content-type": media_type, **(headers or {})},
    )


def _fetcher(handler, **kwargs):
    return WebpageFetcher(transport=httpx2.MockTransport(handler), **kwargs)


def _pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=300)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def test_extracts_body_and_metadata_with_pinned_connection():
    requested = []

    def handler(request):
        requested.append(request.url.path)
        assert request.url.host == _PUBLIC_IP
        assert request.headers["host"] == "example.org"
        assert request.extensions["sni_hostname"] == "example.org"
        assert "cookie" not in request.headers
        assert "authorization" not in request.headers
        if request.url.path == "/robots.txt":
            assert request.url.query == b""
            return _response(404, headers={"set-cookie": "id=example"})
        assert request.url.query == b"version=1"
        return _response(text=_PAGE)

    source = _fetcher(handler).fetch("https://example.org/article?version=1#paragraph")

    assert requested == ["/robots.txt", "/article"]
    assert str(source.url) == "https://example.org/article?version=1"
    assert str(source.canonical_url) == "https://example.org/paper"
    assert source.title == "Research & evidence"
    assert source.snippet == "A primary source"
    assert source.extracted_text == (
        "Evidence\n\nData from one study supports this result.\n\n"
        "More evidence.\n\nSecond paragraph & details.\n\nOriginal study"
    )
    assert source.content_type == "text/html"
    assert source.retrieved_at.utcoffset().total_seconds() == 0
    assert str(source.discovered_links[0].url) == "https://example.org/original"


def test_pdf_fetch_passes_string_url_to_extractor(monkeypatch):
    from app.models.source import Source

    def extractor(body, url, retrieved_at):
        assert isinstance(url, httpx2.URL)
        return Source(url=str(url), title="RFC", extracted_text="PDF text", content_type="application/pdf", retrieved_at=retrieved_at)

    monkeypatch.setattr("app.web.fetch.extract_pdf", extractor)

    def handler(request):
        if request.url.path == "/robots.txt":
            assert request.headers["Accept"] == "text/plain"
            return _response(404)
        assert "application/pdf" in request.headers["Accept"]
        return _response(text="%PDF-1.7", media_type="application/pdf")

    source = _fetcher(handler).fetch("https://example.org/rfc.pdf")
    assert source.extracted_text == "PDF text"


def test_honors_robots_groups_and_wildcard_before_fetching_page():
    def handler(request):
        assert request.url.path == "/robots.txt"
        return _response(
            text="User-agent: WebResearchAgent\nDisallow: /private/*/detail$\n",
            media_type="text/plain",
        )

    with pytest.raises(WebpageFetchError) as error:
        _fetcher(handler).fetch("https://example.org/private/one/detail")
    assert error.value.code == "robots_denied"


def test_checks_robots_for_redirect_destination_and_preserves_final_url():
    seen = []

    def handler(request):
        origin, path = request.headers["host"], request.url.path
        seen.append((origin, path))
        if path == "/robots.txt":
            return _response(404)
        if origin == "example.org":
            return _response(302, headers={"location": "https://other.example/article"})
        return _response(text='<link rel="canonical" href="https://example.org/other"><p>Final page</p>')

    source = _fetcher(handler).fetch("https://example.org/article")

    assert seen == [
        ("example.org", "/robots.txt"), ("example.org", "/article"),
        ("other.example", "/robots.txt"), ("other.example", "/article"),
    ]
    assert str(source.url) == "https://other.example/article"
    assert source.canonical_url is None
    assert source.extracted_text == "Final page"


@pytest.mark.parametrize("url, code", [
    ("https://127.0.0.1/article", "unsafe_url"),
    ("https://[::1]/article", "unsafe_url"),
    ("https://[::ffff:127.0.0.1]/article", "unsafe_url"),
    ("https://internal.example/article", "unsafe_url"),
    ("https://anonymous:example@example.org/", "unsafe_url"),
    ("https://example.org:8000/", "unsafe_url"),
    ("file:///etc/hosts", "invalid_url"),
])
def test_rejects_unsafe_destinations_before_sending_request(url, code):
    def handler(request):
        pytest.fail("Rejected destination was sent to the transport")

    with pytest.raises(WebpageFetchError) as error:
        _fetcher(handler).fetch(url)
    assert error.value.code == code
    assert "anonymous" not in str(error.value)


def test_revalidates_dns_between_robots_and_page(monkeypatch):
    addresses = iter((_PUBLIC_IP, "192.168.1.1"))

    def resolve(host, port, *, type):
        return [(socket.AF_INET, type, 0, "", (next(addresses), 0))]

    def handler(request):
        assert request.url.path == "/robots.txt"
        return _response(404)

    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    with pytest.raises(WebpageFetchError) as error:
        _fetcher(handler).fetch("https://example.org/")
    assert error.value.code == "unsafe_url"


@pytest.mark.parametrize("path", ["/robots.txt", "/article"])
def test_rejects_redirect_to_nonpublic_target(path):
    def handler(request):
        assert request.headers["host"] == "example.org"
        if request.url.path == path:
            return _response(302, headers={"location": "https://internal.example/"})
        return _response(404)

    with pytest.raises(WebpageFetchError) as error:
        _fetcher(handler).fetch("https://example.org/article")
    assert error.value.code == "unsafe_url"


def test_limits_redirects_and_does_not_recheck_same_origin_robots():
    seen = []

    def handler(request):
        seen.append(request.url.path)
        if request.url.path == "/robots.txt":
            return _response(404)
        return _response(302, headers={"location": "/loop"})

    with pytest.raises(WebpageFetchError) as error:
        _fetcher(handler, max_redirects=1).fetch("https://example.org/article")
    assert error.value.code == "redirect"
    assert seen == ["/robots.txt", "/article", "/loop"]


@pytest.mark.parametrize("status, code", [
    (401, "http_status"), (403, "http_status"), (429, "rate_limited"), (503, "http_status"),
])
def test_reports_page_http_failures_without_retrying(status, code):
    seen = []

    def handler(request):
        seen.append(request.url.path)
        return _response(404 if request.url.path == "/robots.txt" else status)

    with pytest.raises(WebpageFetchError) as error:
        _fetcher(handler).fetch("https://example.org/article")
    assert (error.value.code, error.value.status_code) == (code, status)
    assert seen == ["/robots.txt", "/article"]


def test_unavailable_robots_blocks_page():
    def handler(request):
        assert request.url.path == "/robots.txt"
        return _response(503)

    with pytest.raises(WebpageFetchError) as error:
        _fetcher(handler).fetch("https://example.org/article")
    assert (error.value.code, error.value.status_code) == ("robots_unavailable", 503)


@pytest.mark.parametrize("directive", ["Crawl-delay: 30", "Request-rate: 1/30s"])
def test_published_interval_can_exceed_the_fetch_budget(directive):
    def handler(request):
        assert request.url.path == "/robots.txt"
        return _response(text=f"User-agent: *\n{directive}\n", media_type="text/plain")

    with pytest.raises(WebpageFetchError) as error:
        _fetcher(handler, timeout=5).fetch("https://example.org/article")
    assert error.value.code == "crawl_delay"


def test_rejects_host_with_mixed_public_and_private_dns_answers(monkeypatch):
    def resolve(host, port, *, type):
        return [
            (socket.AF_INET, type, 0, "", (_PUBLIC_IP, 0)),
            (socket.AF_INET, type, 0, "", ("10.0.0.5", 0)),
        ]

    def handler(request):
        pytest.fail("A destination with mixed DNS answers was sent to the transport")

    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    with pytest.raises(WebpageFetchError) as error:
        _fetcher(handler).fetch("https://example.org/article")
    assert error.value.code == "unsafe_url"


@pytest.mark.parametrize("page, code", [
    (_response(text="%PDF", media_type="application/pdf"), "unsupported_content"),
    (_response(text=_PAGE, headers={"content-encoding": "gzip"}), "unsupported_encoding"),
    (_response(text="", headers={"content-length": "1000"}), "too_large"),
    (_response(text="<p>" + "x" * 200 + "</p>"), "too_large"),
    (_response(text="<script>ignore()</script><div hidden>secret</div>"), "empty_content"),
])
def test_rejects_unsupported_empty_or_oversized_responses(page, code):
    def handler(request):
        return _response(404) if request.url.path == "/robots.txt" else page

    with pytest.raises(WebpageFetchError) as error:
        _fetcher(handler, max_bytes=100).fetch("https://example.org/article")
    assert error.value.code == code


def test_honors_html_charset_and_heading_fallback():
    def handler(request):
        if request.url.path == "/robots.txt":
            return _response(404)
        return httpx2.Response(
            200,
            headers={"content-type": "text/html; charset=windows-1252"},
            stream=httpx2.ByteStream(b"<h1>Caf\xe9</h1><p>Some text.</p>"),
        )

    source = _fetcher(handler).fetch("https://example.org/article")
    assert source.title == "Café"
    assert source.extracted_text == "Café\n\nSome text."


def test_network_timeout_error_is_sanitized():
    def handler(request):
        raise httpx2.ReadTimeout("sensitive upstream details")

    with pytest.raises(WebpageFetchError) as error:
        _fetcher(handler).fetch("https://example.org/article")
    assert error.value.code == "timeout"
    assert "upstream" not in str(error.value)
