"""Browser check against a running local frontend. Use --live for real research."""

import argparse
import json
import re
from urllib.parse import urlsplit
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

TECHNICAL = "What is RAM?"
FOLLOW_UP = "How does it differ from an SSD for a personal computer?"
SOURCE = "https://example.org/memory"


def fixture_api(route, conversations):
    request = route.request
    parts = urlsplit(request.url).path.split("/conversations", 1)[1].strip("/").split("/")
    key = parts[0]
    if not key:
        if request.method == "POST":
            key = str(uuid4())
            conversations[key] = {"id": key, "title": "New conversation", "archived": False,
                                  "revision": 0, "messages": []}
            return route.fulfill(status=201, json=conversations[key])
        return route.fulfill(json=list(conversations.values()))

    item = conversations[key]
    if len(parts) == 2 and parts[1] == "messages":
        question = request.post_data_json["text"]
        if question == FOLLOW_UP and not item.get("failure_checked"):
            item["failure_checked"] = True
            return route.fulfill(status=503, json={})
        if not item["messages"]:
            item["title"] = question
        user_id = str(uuid4())
        item["messages"].extend([
            {"id": user_id, "role": "user", "text": question, "status": "completed", "sources": []},
            {"id": str(uuid4()), "role": "assistant", "status": "queued", "progress": "Waiting for research.",
             "sources": [], "research_run_id": str(uuid4()), "reply_to": user_id},
        ])
        return route.fulfill(status=201, json=item)

    result = json.loads(json.dumps(item))
    for message in item["messages"]:
        if message["status"] == "queued":
            message.update(status="running", progress="Reading a source.")
        elif message["status"] == "running":
            message.update(status="partial" if len(item["messages"]) > 2 else "completed",
                           text=f"Fixture answer. [Source 1]({SOURCE})",
                           progress="One source was unavailable.", sources=[{"url": SOURCE}])
    return route.fulfill(json=result)


def run(live: bool, channel: str, base_url: str) -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=channel, headless=False)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        if not live:
            conversations = {}
            page.route(re.compile(r"/api/v1/conversations(?:[/?]|$)"),
                       lambda route: fixture_api(route, conversations))
        page.goto(base_url, wait_until="networkidle")
        workspace = page.get_by_role("navigation", name="Conversations")
        expect(workspace).to_be_visible()
        new_conversation = workspace.get_by_role("button", name="New conversation", exact=True).first
        new_conversation.click()
        expect(page.get_by_role("heading", name="New conversation", exact=True)).to_be_visible()
        for index, question in enumerate((TECHNICAL, FOLLOW_UP)):
            label = "Follow-up question" if index else "Research question"
            textbox = page.get_by_role("textbox", name=label, exact=True)
            textbox.fill(question)
            send = page.get_by_role("button", name="Send question", exact=True)
            send.click()
            if index and not live:
                expect(page.get_by_text("The conversation API returned HTTP 503.")).to_be_visible()
                expect(textbox).to_have_value(question)
                send.click()
            reply = page.locator(".conversation-message--assistant").nth(index)
            status = reply.get_by_role("status")
            expect(status).to_be_visible(timeout=15_000)
            if not live:
                expect(status).to_have_text(re.compile(r"^queued"))
                expect(status).to_have_text(re.compile(r"^running"))
            terminal = re.compile("^(completed|partial|failed|cancelled)$") if live else ("partial" if index else "completed")
            expect(status).to_have_text(terminal, timeout=240_000 if live else 10_000)
            expect(reply.get_by_text("Loading answer…", exact=True)).to_have_count(0)
            citation = reply.locator(".markdown a").first
            if not live:
                expect(citation).to_have_attribute("href", SOURCE)
            sources = reply.locator("summary")
            if sources.count():
                sources.click()
            print(json.dumps({"question": question, "status": status.inner_text(),
                              "citations": reply.locator(".markdown a").count(),
                              "sources": reply.locator("details li").count(),
                              "progress": reply.locator(":scope > p").all_inner_texts()}), flush=True)
        follow_up = page.locator(".conversation-message--user").get_by_text(FOLLOW_UP, exact=True)
        page.reload(wait_until="networkidle")
        expect(follow_up).to_be_visible()
        new_conversation.click()
        expect(page.get_by_role("heading", name="New conversation", exact=True)).to_be_visible()
        expect(follow_up).to_have_count(0)
        workspace.get_by_role("button", name=TECHNICAL, exact=True).first.click()
        expect(follow_up).to_be_visible()
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        print("Refresh, conversation switching, and mobile width passed.", flush=True)
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--channel", default="chrome")
    parser.add_argument("--url", default="http://localhost:5173")
    args = parser.parse_args()
    run(args.live, args.channel, args.url)
