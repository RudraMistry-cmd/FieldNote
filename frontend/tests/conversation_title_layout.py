"""Visible, mocked conversation title layout check; no backend or model calls."""

import re
from pathlib import Path
from tempfile import gettempdir
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


TITLE = "Compare SQLite and PostgreSQL for concurrent write handling…"
QUESTION = "Compare SQLite and PostgreSQL for concurrent write handling and operational overhead. Address both databases for both criteria."


def run(base_url="http://127.0.0.1:5174"):
    conversation = {"id": "title-layout", "title": TITLE, "archived": False, "revision": 1,
                    "messages": [{"id": "question", "role": "user", "text": QUESTION,
                                  "status": "completed", "sources": []}]}
    short_conversation = {"id": "short-title", "title": "What is RAM?", "archived": False,
                          "revision": 0, "messages": []}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        errors = []
        failed_requests = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
        page.on("requestfailed", lambda request: failed_requests.append(
            (urlsplit(request.url).path, request.failure)))

        def fixture(route):
            path = urlsplit(route.request.url).path
            if path == "/api/v1/conversations":
                return route.fulfill(json=[conversation, short_conversation])
            if path == "/api/v1/conversations/title-layout":
                return route.fulfill(json=conversation)
            if path == "/api/v1/conversations/short-title":
                return route.fulfill(json=short_conversation)
            return route.fulfill(status=404, json={"detail": "Unknown fixture route"})

        page.route(re.compile(r"/api/v1/conversations(?:[/?]|$)"), fixture)
        page.route(re.compile(r"/api/health(?:[/?]|$)"),
                   lambda route: route.fulfill(json={"status": "ok"}))
        page.goto(base_url, wait_until="networkidle")
        page.get_by_role("navigation", name="Conversations").get_by_role("button", name=TITLE).click()
        heading = page.get_by_role("heading", name=TITLE, exact=True)
        for width, height in ((1440, 900), (390, 844)):
            page.set_viewport_size({"width": width, "height": height})
            heading.wait_for(state="visible")
            metrics = heading.evaluate("""element => {
                const style = getComputedStyle(element);
                return {height: element.getBoundingClientRect().height,
                    lineHeight: parseFloat(style.lineHeight),
                    fontSize: parseFloat(style.fontSize),
                    scrollWidth: document.documentElement.scrollWidth,
                    viewportWidth: innerWidth};
            }""")
            assert metrics["height"] <= metrics["lineHeight"] * 2.1, metrics
            assert metrics["scrollWidth"] <= metrics["viewportWidth"], metrics
            assert page.locator(".conversation-message--user p").inner_text() == QUESTION
            page.screenshot(path=str(Path(gettempdir()) / f"fieldnote-title-{width}.png"))
            print(f"{width}x{height}: {metrics}", flush=True)
        page.get_by_role("navigation", name="Conversations").get_by_role("button", name="What is RAM?").click()
        short_heading = page.get_by_role("heading", name="What is RAM?", exact=True)
        assert short_heading.evaluate("element => parseFloat(getComputedStyle(element).fontSize) > 20")
        assert short_heading.evaluate(
            "element => element.getBoundingClientRect().height <= parseFloat(getComputedStyle(element).lineHeight) * 1.1")
        assert not errors, errors
        assert all(reason == "net::ERR_ABORTED" for _, reason in failed_requests), failed_requests
        print(f"Console errors: {len(errors)}; failed requests: {failed_requests}", flush=True)
        browser.close()


if __name__ == "__main__":
    run()
