"""Mocked browser regression for project deletion's stale-detail reload."""

import os
import re
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


def run(base_url=None, viewport=None):
    base_url = base_url or os.environ.get("FIELDNOTE_BROWSER_URL", "http://127.0.0.1:5174")
    viewport = viewport or {"width": 1280, "height": 800}
    project_id = "project-delete-fixture"
    remaining_id = "project-remaining-fixture"
    deleted = False
    detail_gets_after_delete = []
    remaining_gets = []
    remaining_patches = []
    errors = []

    def project(identifier, title):
        return {"id": identifier, "title": title, "description": "", "instructions": "",
                "archived": False, "deleted": False, "revision": 1, "conversation_count": 0,
                "research_run_count": 0, "source_count": 0, "finding_count": 0,
                "note_count": 0, "memory_count": 0}

    def detail(identifier, title):
        return {**project(identifier, title), "conversations": [], "research_runs": [],
                "sources": [], "findings": [], "notes": [], "memory": [], "conversions": []}

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=False)
        page = browser.new_page(viewport=viewport)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)

        def fixture(route):
            nonlocal deleted
            path = urlsplit(route.request.url).path
            if path == "/api/v1/projects":
                return route.fulfill(json=[project(remaining_id, "Remaining project")] if deleted else
                                     [project(project_id, "Disposable project"), project(remaining_id, "Remaining project")])
            if path == f"/api/v1/projects/{project_id}" and route.request.method == "DELETE":
                deleted = True
                return route.fulfill(status=204)
            if path == f"/api/v1/projects/{project_id}":
                if deleted:
                    detail_gets_after_delete.append(path)
                    return route.fulfill(status=404, json={"detail": "Project not found."})
                return route.fulfill(json=detail(project_id, "Disposable project"))
            if path == f"/api/v1/projects/{remaining_id}":
                if route.request.method == "PATCH":
                    remaining_patches.append(path)
                else:
                    remaining_gets.append(path)
                return route.fulfill(json=detail(remaining_id, "Remaining project"))
            return route.fulfill(status=404, json={"detail": "Unknown fixture route"})

        page.route(re.compile(r"/api/v1/projects(?:[/?]|$)"), fixture)
        page.route(re.compile(r"/api/health(?:[/?]|$)"), lambda route: route.fulfill(json={"status": "ok"}))
        page.route(re.compile(r"/api/research(?:[/?]|$)"), lambda route: route.fulfill(json=[]))
        page.route(re.compile(r"/api/v1/conversations(?:[/?]|$)"), lambda route: route.fulfill(json=[]))
        page.goto(base_url, wait_until="networkidle")
        page.get_by_role("button", name="Projects", exact=True).click()
        expect(page.get_by_role("heading", name="Disposable project")).to_be_visible()
        page.get_by_role("button", name="Delete", exact=True).click()
        page.get_by_role("button", name="Delete project", exact=True).click()
        expect(page.get_by_text("Project deleted; its memory and artifacts were removed.")).to_be_visible()
        expect(page.get_by_role("heading", name="A clear place for a line of inquiry.")).to_be_visible()
        expect(page.get_by_label("Project name")).to_have_value("")
        expect(page.get_by_role("button", name="Remaining project", exact=False)).to_be_visible()
        expect(page.get_by_role("alert")).to_have_count(0)
        assert deleted and not detail_gets_after_delete, detail_gets_after_delete
        page.locator(".project-index").get_by_role("button", name="Remaining project", exact=False).click()
        expect(page.get_by_role("heading", name="Remaining project")).to_be_visible()
        before_save = len(remaining_gets)
        with page.expect_response(lambda response: urlsplit(response.url).path == f"/api/v1/projects/{remaining_id}"
                                  and response.request.method == "GET"):
            page.get_by_role("button", name="Save details").click()
        assert remaining_patches and len(remaining_gets) > before_save
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    run(viewport={"width": 1280, "height": 800})
    run(viewport={"width": 390, "height": 844})
