"""Check research history after a fresh visit and reload against the proxy stub."""

import sys
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


def run(base_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        errors, failed = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
        page.on("response", lambda response: failed.append((response.status, urlsplit(response.url).path))
                if response.status >= 400 else None)
        for _ in range(2):
            page.goto(base_url, wait_until="networkidle")
            page.get_by_role("button", name="Investigations", exact=True).click()
            expect(page.get_by_role("button", name="Proxy history fixture", exact=True)).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors, errors
        assert not failed, failed
        print("Fresh visit and reload retained server research history; no console or HTTP errors.", flush=True)
        browser.close()


if __name__ == "__main__":
    run(sys.argv[1])
