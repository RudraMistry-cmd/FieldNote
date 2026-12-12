from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from app.api.routes.conversations import conversation_router
from app.models.conversations import SendMessage
from app.models.evidence import EvidenceAssessment, EvidenceReport, EvidenceStatus
from app.models.research import ResearchResult, ResearchStatus
from app.models.source import Source, SourceReference
from app.services.conversations import ConversationService, _automatic_title
from app.services.research_jobs import PersistentResearchJobStore, ResearchJobService, ResearchJobWorker
from app.storage.conversations import ConversationStore


@pytest.fixture
def services(tmp_path: Path):
    jobs = PersistentResearchJobStore(tmp_path / "jobs.sqlite3")
    return ConversationService(ConversationStore(jobs)), ResearchJobService(store=jobs)


def test_persistence_order_context_and_isolation(services):
    conversations, jobs = services
    first = conversations.create("First")
    second = conversations.create("Second")
    questions = ["Question zero", "A" * 600, "Question two", "Question three", "Question four"]
    for question in questions:
        turn = conversations.send(first.id, SendMessage(text=question))
    separate = conversations.send(second.id, SendMessage(text="A different topic"))
    final = conversations.send(first.id, SendMessage(text="How does it work?", response_language="hi"))
    last = jobs.get_job(final.messages[-1].research_run_id)
    assert last.request.question == "How does it work?"
    assert last.request.response_language == "hi"
    assert last.request.prior_user_questions == ("A" * 500, *questions[-3:])
    assert last.parent_job_id == turn.messages[-1].research_run_id
    assert jobs.get_job(separate.messages[-1].research_run_id).request.prior_user_questions == ()
    assert [message.role for message in final.messages] == ["user", "assistant"] * 6
    assert final.messages[-1].reply_to == final.messages[-2].id
    reopened = PersistentResearchJobStore(conversations.store.jobs.path)
    assert ConversationService(ConversationStore(reopened)).get(first.id) == final


def test_api_crud_search_and_validation(services):
    conversations, jobs = services
    app = FastAPI()
    app.include_router(conversation_router(conversations))
    client = TestClient(app)
    base = "/v1/conversations"
    created = client.post(base, json={})
    assert created.status_code == 201
    path = f"{base}/{created.json()['id']}"
    assert client.patch(path, json={}).status_code == 422
    assert client.post(f"{path}/messages", json={"text": "x" * 2001}).status_code == 422
    assert client.post(f"{path}/messages", json={"text": " "}).status_code == 422
    rejected = client.post(f"{path}/messages", json={"text": "RAM", "api_key": "private-test-value"})
    assert rejected.status_code == 422
    assert "private-test-value" not in rejected.text
    sent = client.post(f"{path}/messages", json={"text": "What is RAM?", "response_language": "hi"})
    assert sent.status_code == 201
    assert sent.json()["messages"][-1]["status"] == "queued"
    run_id = sent.json()["messages"][-1]["research_run_id"]
    assert jobs.get_job(run_id).request.response_language == "hi"
    renamed = client.patch(path, json={"title": "Hardware notebook"}).json()
    assert renamed["revision"] == 2
    assert len(client.get(base, params={"q": "what is ram"}).json()) == 1
    assert client.post(f"{path}/archive").json()["archived"] is True
    assert client.get(base).json() == []
    assert client.post(f"{path}/messages", json={"text": "Continue"}).status_code == 409
    assert len(client.get(base, params={"archived": True, "q": "notebook"}).json()) == 1
    assert client.post(f"{path}/restore").json()["archived"] is False
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404
    assert client.get(base, params={"q": "what is ram"}).json() == []
    assert client.get(f"{base}/{uuid4()}").status_code == 404


def test_global_conversation_list_excludes_project_scope_and_conversion_keeps_unscoped_choice(services):
    conversations, _ = services
    app = FastAPI()
    app.include_router(conversation_router(conversations))
    client = TestClient(app)
    global_id = client.post("/v1/conversations", json={"title": "Global candidate"}).json()["id"]
    scoped_id = client.post("/v1/conversations", json={"title": "Project discussion"}).json()["id"]
    project_id = client.post("/v1/projects", json={"title": "Notebook"}).json()["id"]
    linked = client.post(f"/v1/projects/{project_id}/conversations", json={"conversation_id": scoped_id})
    assert linked.status_code == 200

    def listed(query=""):
        response = client.get("/v1/conversations", params={"q": query, "archived": False})
        assert response.status_code == 200
        return {item["id"] for item in response.json()}

    assert listed() == {global_id}
    assert listed("Project discussion") == set()
    assert client.post(f"/v1/conversations/{scoped_id}/archive").status_code == 200
    assert client.get("/v1/conversations", params={"archived": True}).json() == []
    assert scoped_id in {item["conversation_id"] for item in client.get(f"/v1/projects/{project_id}").json()["conversations"]}
    converted = client.post(f"/v1/projects/{project_id}/convert", json={
        "conversation_id": global_id, "include_sources": False, "include_findings": False,
    })
    assert converted.status_code == 201
    assert converted.json()["conversation_id"] == global_id
    assert listed() == set()
    assert {item["conversation_id"] for item in client.get(f"/v1/projects/{project_id}").json()["conversations"]} == {global_id, scoped_id}


@pytest.mark.parametrize("question,expected", [
    ("  What is RAM?   Explain its role in a computer.  ", "What is RAM?"),
    ("Compare SQLite and PostgreSQL for concurrent write handling and operational overhead. "
     "Address both databases for both criteria.",
     "Compare SQLite and PostgreSQL for concurrent write handling…"),
    ("How do   context variables\n propagate across asyncio tasks?", "How do context variables propagate across asyncio tasks?"),
])
def test_automatic_conversation_title_is_concise_and_normalized(question, expected):
    assert _automatic_title(question) == expected
    assert len(_automatic_title(question)) <= 64


def test_auto_title_does_not_change_stored_question_search_or_explicit_names(services):
    conversations, jobs = services
    question = ("Compare SQLite and PostgreSQL for concurrent write handling and operational overhead. "
                "Address both databases for both criteria.")
    conversation = conversations.create("New conversation")
    sent = conversations.send(conversation.id, SendMessage(text=question))
    assert sent.title == _automatic_title(question)
    assert sent.messages[0].text == question
    assert jobs.get_job(sent.messages[-1].research_run_id).request.question == question
    assert conversations.list("Address both databases", False, 10)[0].id == conversation.id

    named = conversations.create("Project research notebook")
    assert conversations.send(named.id, SendMessage(text=question)).title == "Project research notebook"
    renamed = conversations.create("New conversation")
    conversations.update(renamed.id, title="My exact research name")
    assert conversations.send(renamed.id, SendMessage(text=question)).title == "My exact research name"


def test_linked_worker_partial_citations_reuse_and_cancel(services):
    conversations, jobs = services
    item = conversations.create("Memory")
    question = SendMessage(text="What is RAM?")
    source = Source(url="https://example.org/ram", title="RAM",
                    source_id="ram", extracted_text="RAM is volatile memory.")
    evidence = EvidenceReport(assessments=[EvidenceAssessment(
        claim="RAM is volatile memory.", status=EvidenceStatus.VERIFIED,
        sources=[SourceReference(url=source.url, source_id=source.source_id)],
        excerpts=["RAM is volatile memory."], direct_support=True,
        independent_source_count=1, rationale="Verified excerpt.",
    )])

    class Runner:
        def run(self, _request):
            return ResearchResult(status=ResearchStatus.PARTIAL, evidence=evidence, sources=[source],
                                  answer="RAM is volatile memory. [Source 1](https://example.org/ram)")

    queued = conversations.send(item.id, question).messages[-1]
    assert queued.status == ResearchStatus.QUEUED
    worker = ResearchJobWorker(ResearchJobService(store=conversations.store.jobs, runner=Runner()))
    worker.start()
    try:
        deadline = monotonic() + 3
        reply = conversations.get(item.id).messages[-1]
        while reply.status in {ResearchStatus.QUEUED, ResearchStatus.RUNNING} and monotonic() < deadline:
            sleep(0.01)
            reply = conversations.get(item.id).messages[-1]
    finally:
        worker.stop()
    assert reply.status == ResearchStatus.PARTIAL
    assert reply.text == "RAM is volatile memory. [Source 1](https://example.org/ram)"
    assert reply.sources == [SourceReference(url=source.url, source_id=source.source_id)]
    assert "extracted_text" not in reply.model_dump_json()
    reused = conversations.send(item.id, question.model_copy(update={"reuse_verified": True})).messages[-1]
    assert reused.reused and reused.research_run_id == reply.research_run_id
    assert "Reused directly verified evidence" in reused.text
    fresh = conversations.send(item.id, SendMessage(text="How is it different from SSD?", reuse_verified=True)).messages[-1]
    assert not fresh.reused and fresh.research_run_id != reply.research_run_id
    jobs.cancel_job(fresh.research_run_id)
    assert conversations.get(item.id).messages[-1].status == ResearchStatus.CANCELLED


def test_explicit_reuse_without_verified_evidence_enqueues_fresh_research(services):
    conversations, jobs = services
    item = conversations.create("Unresolved question")
    question = SendMessage(text="What is RAM?", reuse_verified=True)
    first = conversations.send(item.id, question).messages[-1]
    jobs.cancel_job(first.research_run_id)
    second = conversations.send(item.id, question).messages[-1]
    assert second.status == ResearchStatus.QUEUED
    assert not second.reused
    assert jobs.get_job(second.research_run_id).parent_job_id == first.research_run_id
