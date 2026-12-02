"""Run the release browser checks against an isolated, locally served checkout."""

import argparse
import json
import os
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

BASE = os.getenv("FIELDNOTE_BROWSER_URL", "http://127.0.0.1:5175")
VIEWPORTS = [(1440, 900), (1280, 800), (768, 1024), (390, 844)]
SCENARIOS = {
    "technical": "Compare asyncio tasks and asyncio.to_thread for context variable propagation. "
                 "Use https://docs.python.org/3/library/asyncio-task.html and https://docs.python.org/3/library/contextvars.html",
    "comparison": "Compare SQLite and PostgreSQL for concurrent writes and operational overhead. "
                  "Use https://sqlite.org/whentouse.html and https://www.postgresql.org/docs/current/mvcc-intro.html",
    "document": "What five essential characteristics of cloud computing does NIST define? "
                "Use the exact definitions and document page in "
                "https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-145.pdf",
    "document-alternate": "What does Guideline 9 of the original WCAG 1.0 document say about device independence? "
                          "Give the section and the physical page using "
                          "https://www.w3.org/TR/WAI-WEBCONTENT/wai-pageauth.pdf",
    "unavailable-source": "What are Python context variables? Use https://docs.python.org/3/library/contextvars.html "
                          "and check https://docs.python.org/3/library/fieldnote-audit-missing.html",
    "keyword": "Explain what random access memory is and how it differs from long-term storage.",
    "holdout": "Compare Python list and tuple for mutability and item access. "
               "Use https://docs.python.org/3/library/stdtypes.html",
}


def diagnostics(page):
    errors, failures = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
    page.on("response", lambda response: failures.append(
        [response.status, urlsplit(response.url).path]) if response.status >= 400 else None)
    return errors, failures


def browser_checks(browser, output):
    observations = []
    for width, height in VIEWPORTS:
        page = browser.new_page(viewport={"width": width, "height": height}, reduced_motion="reduce")
        errors, failures = diagnostics(page)
        page.goto(BASE)
        for label, api in [("Projects", "projects"), ("Evidence", "graph/claims"),
                           ("Analysis", "analysis"), ("Workflows", "workflows/templates"), ("Monitors", "monitors")]:
            with page.expect_response(lambda response: urlsplit(response.url).path == f"/api/v1/{api}") as call:
                button = page.get_by_role("button", name=label, exact=True)
                button.click()
            expect(button).to_have_attribute("aria-pressed", "true")
            assert call.value.ok and "application/json" in call.value.headers.get("content-type", ""), label
        page.get_by_role("button", name="New monitor").press("Enter")
        expect(page.get_by_role("form", name="New monitor")).to_be_visible()
        expect(page.get_by_label("Allow unattended checks while the backend runs")).not_to_be_checked()
        page.get_by_label("Name", exact=True).focus()
        page.keyboard.press("Tab")
        expect(page.get_by_role("combobox", name="Scope", exact=True)).to_be_focused()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.screenshot(path=output / f"monitor-{width}x{height}.png", full_page=True)
        page.get_by_role("button", name="Conversations", exact=True).click()
        page.get_by_role("button", name="New conversation", exact=True).click()
        page.get_by_role("button", name="Memory", exact=True).click()
        expect(page.get_by_text("No summary is in use.")).to_be_visible()
        page.get_by_role("button", name="Rebuild summary").click()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.get_by_role("button", name="Investigations", exact=True).click()
        expect(page.get_by_role("button", name="Start research")).to_be_visible()
        page.screenshot(path=output / f"investigations-{width}x{height}.png", full_page=True)
        observations.append({"width": width, "height": height, "errors": errors, "failed_responses": failures})
        page.close()
    return observations


def summarize_job(job):
    result = job.get("result") or {}
    events = job["progress"]["events"]
    synthesis = result.get("synthesis") or {}
    sources = result.get("sources", [])
    source_ids = {item.get("source_id"): item for item in sources}
    citations = synthesis.get("citations", [])
    unsupported = []
    for citation in citations:
        source = source_ids.get(citation["source_id"])
        pages = source.get("pages", []) if source else []
        found = source and source.get("url") == citation["url"] and (
            citation["excerpt"] in (source.get("extracted_text") or "")
            or any(citation["excerpt"] in page["text"] for page in pages)
        )
        if not found:
            unsupported.append(citation["number"])
    return {
        "id": job["job_id"], "status": job["status"], "sources": len(sources),
        "citations": len(citations), "claim_count": len(synthesis.get("claim_ids", [])),
        "mode": synthesis.get("mode"), "diagnostic": result.get("diagnostic"),
        "error": job.get("error"), "unsupported_citations": unsupported, "events": events,
        "search": (result.get("research_debug") or {}).get("searches", []),
        "fetch": (result.get("research_debug") or {}).get("fetches", []),
        "citation_details": citations, "answer": result.get("answer"),
        "subject": job["request"].get("subject"), "resolved": job["request"]["question"],
        "original": job["request"].get("original_question") or job["request"]["question"],
        "coverage": result.get("coverage", []),
    }


def wait_job(page, job_id, start, timeout=330):
    first_progress = None
    while monotonic() - start < timeout:
        response = page.request.get(f"{BASE}/api/research/{job_id}", timeout=10_000)
        assert response.ok, f"Research API returned HTTP {response.status}"
        job = response.json()
        elapsed = round(monotonic() - start, 2)
        if first_progress is None and job["progress"]["events"]:
            first_progress = elapsed
        if job["status"] in {"completed", "partial", "failed", "cancelled"}:
            return {**summarize_job(job), "elapsed": elapsed, "first_progress": first_progress}
        page.wait_for_timeout(1600)
    return {**summarize_job(job), "elapsed": round(monotonic() - start, 2), "browser_deadline": True,
            "first_progress": first_progress}


def live_check(browser, output, scenario, *, inspect_report=False):
    question = SCENARIOS[scenario]
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors, failures = diagnostics(page)
    page.goto(BASE)
    page.get_by_role("button", name="Investigations", exact=True).click()
    draft = page.get_by_role("textbox", name="Research question", exact=True)
    draft.click()
    page.keyboard.insert_text(question)
    expect(draft).to_have_value(question)
    expect(page.get_by_role("button", name="Start research")).to_be_enabled()
    start = monotonic()
    with page.expect_response(lambda r: r.request.method == "POST" and urlsplit(r.url).path == "/api/research") as call:
        page.get_by_role("button", name="Start research").click()
    assert call.value.ok, call.value.status
    report = wait_job(page, call.value.json()["job_id"], start)
    page.screenshot(path=output / f"research-{scenario}.png", full_page=True)
    if inspect_report and report["citations"]:
        screen_checks = []
        heading = page.get_by_role("heading", name="Research report")
        expect(heading).to_be_visible(timeout=12_000)
        for width, height in ((1440, 900), (390, 844)):
            page.set_viewport_size({"width": width, "height": height})
            expect(heading).to_be_visible()
            buttons = page.get_by_role("article", name="Research report").get_by_role("button", name="Source 1", exact=True)
            first = buttons.first
            expect(first).to_be_visible()
            first.focus()
            expect(first).to_be_focused()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.screenshot(path=output / f"report-{scenario}-{width}.png", full_page=True)
            first.press("Enter")
            detail = page.get_by_role("dialog", name="Source details")
            expect(detail).to_be_visible()
            page.keyboard.press("Escape")
            expect(detail).to_be_hidden()
            screen_checks.append({"viewport": [width, height], "focused_citation": True, "source_dialog": True})
        report["screen_checks"] = screen_checks
    page.close()
    return {"question": question, **report, "browser_errors": errors, "failed_responses": failures}


def followup_check(browser, output):
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors, failures = diagnostics(page)
    page.goto(BASE)
    page.get_by_role("button", name="New conversation", exact=True).click()
    reports = []
    for label, question in [("Research question", "Infinix GT 30 Pro specifications"),
                            ("Follow-up question", "How much watt charging does it support?")]:
        page.get_by_role("textbox", name=label, exact=True).click()
        page.keyboard.insert_text(question)
        start = monotonic()
        with page.expect_response(lambda r: r.request.method == "POST" and
                                  urlsplit(r.url).path.endswith("/messages")) as call:
            page.get_by_role("button", name="Send question", exact=True).click()
        assert call.value.ok, call.value.status
        reply = call.value.json()["messages"][-1]
        if reply["research_run_id"]:
            report = wait_job(page, reply["research_run_id"], start)
        else:
            report = {"status": "clarification", "answer": reply["text"]}
        reports.append({"question": question, **report})
    page.screenshot(path=output / "subject-follow-up.png", full_page=True)
    page.close()
    return {"turns": reports, "browser_errors": errors, "failed_responses": failures}


def monitor_check(browser, output):
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors, failures = diagnostics(page)
    page.goto(BASE)
    page.get_by_role("button", name="Monitors", exact=True).click()
    page.get_by_role("button", name="New monitor", exact=True).click()
    for label, value in [("Name", "SQLite source audit"), ("Source URL", "https://sqlite.org/whentouse.html")]:
        page.get_by_role("textbox", name=label, exact=True).click()
        page.keyboard.insert_text(value)
    page.get_by_label("Allow unattended checks while the backend runs").check()
    start = monotonic()
    with page.expect_response(lambda r: r.request.method == "POST" and urlsplit(r.url).path == "/api/v1/monitors") as call:
        page.get_by_role("button", name="Start monitoring", exact=True).click()
    assert call.value.ok, call.value.status
    monitor = call.value.json()
    checks = []
    while monotonic() - start < 35:
        response = page.request.get(f"{BASE}/api/v1/monitors/{monitor['id']}/checks")
        assert response.ok, response.status
        checks = response.json()
        if checks and checks[0]["status"] not in {"queued", "running"}:
            break
        page.wait_for_timeout(1000)
    page.screenshot(path=output / "monitor-live.png", full_page=True)
    page.close()
    return {"monitor": monitor, "checks": checks, "elapsed": round(monotonic() - start, 2),
            "browser_errors": errors, "failed_responses": failures}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--live", choices=SCENARIOS)
    parser.add_argument("--inspect-report", action="store_true")
    parser.add_argument("--followup", action="store_true")
    parser.add_argument("--monitor", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=False)
        if args.live:
            file = f"research-{args.live}.json"
            report = live_check(browser, args.output, args.live, inspect_report=args.inspect_report)
        elif args.followup:
            file = "subject-follow-up.json"
            report = followup_check(browser, args.output)
        elif args.monitor:
            file = "monitor-live.json"
            report = monitor_check(browser, args.output)
        else:
            file = "browser.json"
            report = browser_checks(browser, args.output)
        browser.close()
    (args.output / file).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    if args.live:
        report = {key: report[key] for key in ["id", "status", "sources", "citations", "mode", "elapsed", "diagnostic"]}
    elif args.followup:
        report = [{key: turn.get(key) for key in ("id", "status", "sources", "citations", "elapsed", "subject")}
                  for turn in report["turns"]]
    elif args.monitor:
        report = {"id": report["monitor"]["id"], "elapsed": report["elapsed"],
                  "states": [check["status"] for check in report["checks"]]}
    print(json.dumps(report, ensure_ascii=True))


if __name__ == "__main__":
    main()
