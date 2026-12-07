"""Mocked browser regression for opening a project conversation without provider calls."""

import re
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


def run(base_url="http://127.0.0.1:5174"):
    project_id = "project-1"
    linked_id = "linked-1"
    other_id = "global-1"
    linked = {"id": linked_id, "title": "Project charging research", "archived": False, "revision": 1,
              "messages": [{"id": "user-1", "role": "user", "text": "What charging does it support?",
                            "status": "completed", "sources": []}]}
    other = {"id": other_id, "title": "Global conversation", "archived": False, "revision": 1,
             "messages": []}
    project = {"id": project_id, "title": "Phone research", "description": "", "instructions": "",
               "archived": False, "revision": 1, "conversation_count": 1, "source_count": 0,
               "finding_count": 0, "note_count": 0}
    detail = {**project, "conversations": [{"project_id": project_id, "conversation_id": linked_id,
                                              "title": linked["title"], "provenance": "Project question",
                                              "attached_at": "2026-12-07T00:00:00Z"}],
              "research_runs": [], "sources": [], "findings": [], "notes": [], "memory": [], "conversions": []}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)

        def fixture(route):
            path = urlsplit(route.request.url).path
            if path == "/api/v1/projects":
                return route.fulfill(json=[project])
            if path == f"/api/v1/projects/{project_id}":
                return route.fulfill(json=detail)
            if path == "/api/v1/conversations":
                return route.fulfill(json=[other])
            if path == f"/api/v1/conversations/{linked_id}":
                return route.fulfill(json=linked)
            if path == f"/api/v1/conversations/{other_id}":
                return route.fulfill(json=other)
            return route.fulfill(status=404, json={"detail": "Unknown fixture route"})

        page.route(re.compile(r"/api/v1/(projects|conversations)(?:[/?]|$)"), fixture)
        page.route(re.compile(r"/api/health(?:[/?]|$)"), lambda route: route.fulfill(json={"status": "ok"}))
        page.route(re.compile(r"/api/research(?:[/?]|$)"), lambda route: route.fulfill(json=[]))
        page.goto(base_url, wait_until="networkidle")
        page.get_by_role("button", name="Projects", exact=True).click()
        page.locator(".project-tabs").get_by_role("button", name="Conversations", exact=True).click()
        open_button = page.get_by_role("button", name="Open project conversation: Project charging research")
        expect(open_button).to_be_visible()
        open_button.focus()
        page.keyboard.press("Enter")
        expect(page.get_by_role("heading", name=linked["title"], exact=True)).to_be_visible()
        expect(page.get_by_text("What charging does it support?", exact=True)).to_be_visible()
        expect(page.get_by_role("navigation", name="Conversations").get_by_role("button", name=linked["title"])).to_have_count(0)
        page.get_by_role("navigation", name="Conversations").get_by_role("button", name=other["title"]).click()
        expect(page.get_by_role("heading", name=other["title"], exact=True)).to_be_visible()
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    run()
