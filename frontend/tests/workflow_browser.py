"""Run against Vite with the local backend proxy active. Requires Python Playwright and Chrome."""

import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

BASE = os.environ.get("FIELDNOTE_BROWSER_URL", "http://127.0.0.1:5173")
WORKFLOWS = "**/api/v1/workflows"
RUN_ID = "98bc02f9-a8e4-4823-857a-36da5b156fa7"
JOB_ID = "967c397b-ce66-427d-94af-20833a034645"
TEMPLATE = {"id": "technical_teardown", "name": "Technical teardown", "description": "", "expected_source_types": []}


def check_viewport(browser, viewport):
    page = browser.new_page(viewport=viewport, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda error: errors.append(error.name))
    page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
    page.on("response", lambda response: errors.append(f"{response.status} {urlsplit(response.url).path}")
            if response.status >= 400 else None)
    page.goto(BASE, wait_until="networkidle")
    for label, route in [("Evidence", "graph/claims"), ("Analysis", "analysis"), ("Workflows", "workflows/templates")]:
        with page.expect_response(lambda r: urlsplit(r.url).path == f"/api/v1/{route}") as result:
            page.get_by_role("button", name=label, exact=True).click()
        assert result.value.ok and "application/json" in result.value.headers.get("content-type", ""), (
            route, result.value.status, result.value.headers.get("content-type")
        )

    run = {"id": RUN_ID, "template": TEMPLATE, "objective": {"question": "Explain SQLite WAL", "scope": "Public docs"},
           "policy": {"budget_units": 2}, "budget_used": 0, "delegated": False,
           "delegation_reason": "One lead task fits the objective.", "status": "queued"}
    planned = {"id": "task", "name": "Lead coordinator", "role": "lead_coordinator", "status": "pending",
               "objective": "Review public docs", "source_scope": ["documentation"], "source_count": 0, "recovered": False}
    finished = {**planned, "status": "partial", "research_job_id": JOB_ID, "source_count": 2, "progress": "Sources retained.",
                "diagnostic": {"code": "provider_timeout", "stage": "synthesizing"}}
    output = {"evidence_count": 1, "limitations": ["Synthesis timed out."], "unresolved_gaps": ["Check write contention."],
              "contradictions": [], "passages": [{"id": "edge", "source_url": "https://sqlite.org/wal.html",
                                                 "excerpt": "SQLite WAL retains a write-ahead log."}]}
    state = {"started": False, "polls": 0}

    def detail(route):
        if state["started"]:
            state["polls"] += 1
        if state["polls"] >= 2:
            route.fulfill(json={"run": {**run, "status": "partial", "budget_used": 2}, "tasks": [finished], "output": output})
        else:
            route.fulfill(json={"run": {**run, "status": "running"} if state["started"] else run,
                                "tasks": [{**planned, "status": "running"}] if state["started"] else [planned], "output": None})

    def start(route):
        state["started"] = True
        route.fulfill(json={**run, "status": "running"})

    page.route(WORKFLOWS, lambda route: route.fulfill(status=201, json=run))
    page.route(f"{WORKFLOWS}/{RUN_ID}", detail)
    page.route(f"{WORKFLOWS}/{RUN_ID}/start", start)
    page.get_by_label("Workflow type").select_option("technical_teardown")
    objective = page.get_by_label("Objective", exact=True)
    objective.fill(run["objective"]["question"])
    objective.press("Tab")
    expect(page.get_by_label("Scope and limits")).to_be_focused()
    page.keyboard.type(run["objective"]["scope"])
    page.get_by_role("button", name="Preview workflow plan").click()
    expect(page.get_by_role("status").filter(has_text="Planned")).to_be_visible()
    page.get_by_role("button", name="Start workflow").click()
    expect(page.get_by_text("Lead coordinator · running", exact=True)).to_be_visible()
    expect(page.get_by_text("Lead coordinator · partial", exact=True)).to_be_visible()
    page.get_by_text("Lead coordinator · partial", exact=True).press("Enter")
    expect(page.get_by_text("Diagnostic: provider_timeout · synthesizing")).to_be_visible()
    expect(page.get_by_role("link", name="sqlite.org")).to_have_attribute("href", "https://sqlite.org/wal.html")
    expect(page.get_by_text("Check write contention.")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert not errors, errors
    if output_dir := os.environ.get("FIELDNOTE_BROWSER_SCREENSHOTS"):
        path = Path(output_dir)
        path.mkdir(parents=True, exist_ok=True)
        page.evaluate("window.scrollTo(0, 0)")
        page.screenshot(path=path / f"workflow-{viewport['width']}.png", full_page=True)
    page.close()


def check_response_errors(browser):
    cases = [
        (200, "text/html", "<!doctype html>", "returned HTML. Check the Vite proxy"),
        (502, "text/html", "<!doctype html>", "returned HTML. Check the Vite proxy"),
        (200, "text/plain", "upstream response", "returned a non-JSON response"),
        (200, "application/json", "{", "returned malformed JSON"),
        (503, "application/json", '{"detail":"private-fixture-message"}', "Check that the backend is running"),
    ]
    for status, content_type, body, diagnostic in cases:
        page = browser.new_page()
        page.route(f"{WORKFLOWS}/templates", lambda route: route.fulfill(status=status, content_type=content_type, body=body))
        page.goto(BASE, wait_until="networkidle")
        page.get_by_role("button", name="Workflows", exact=True).click()
        expect(page.get_by_role("alert")).to_contain_text(f"v1 workflows API (HTTP {status})")
        expect(page.get_by_role("alert")).to_contain_text(diagnostic)
        expect(page.get_by_role("alert")).not_to_contain_text("private-fixture-message")
        page.close()


if __name__ == "__main__":
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=False)
        for width, height in [(1440, 900), (768, 1024), (390, 844)]:
            check_viewport(browser, {"width": width, "height": height})
            print(f"{width}x{height}: routing, workflow lifecycle, keyboard, layout and console passed")
        check_response_errors(browser)
        print("HTML, non-JSON and malformed JSON checks passed")
        browser.close()
