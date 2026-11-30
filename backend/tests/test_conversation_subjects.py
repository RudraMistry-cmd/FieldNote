import json
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes.conversations import conversation_router
from app.core.config import Settings
from app.llm import ModelResponse
from app.models.conversations import SendMessage
from app.models.research import ResearchRequest
from app.models.source import Source
from app.planning import plan_research
from app.services.conversations import ConversationService
from app.services.research_jobs import PersistentResearchJobStore, ResearchJobService
from app.storage.conversations import ConversationStore
from app.subjects import ResearchSubject, valid_subject_query

TARGET = "Infinix GT 30 Pro"
OTHER = "Infinix GT 20 Pro"
FOLLOW_UP = "How much watt charging does it support?"
RESOLVED = "How much watt charging does Infinix GT 30 Pro support?"


def setup(path):
    store = PersistentResearchJobStore(path)
    return ConversationService(ConversationStore(store)), ResearchJobService(store)


def ask(conversations, jobs, conversation_id, text):
    detail = conversations.send(conversation_id, SendMessage(text=text))
    return jobs.get_job(detail.messages[-1].research_run_id)


def test_follow_up_preserves_full_model_and_origin_after_restart(tmp_path):
    path = tmp_path / "jobs.sqlite3"
    conversations, jobs = setup(path)
    conversation = conversations.create("Specifications")
    first = conversations.send(conversation.id, SendMessage(text=f"What are the specifications of the {TARGET}?"))
    origin = first.messages[0].id
    assert first.active_subjects == [ResearchSubject(label=TARGET, origin_message_id=origin)]

    before = ask(conversations, jobs, conversation.id, FOLLOW_UP)
    assert before.request.question == RESOLVED
    assert before.request.original_question == FOLLOW_UP
    assert before.request.subject.origin_message_id == origin

    reopened, reopened_jobs = setup(path)
    assert reopened.get(conversation.id).active_subjects == first.active_subjects
    after = ask(reopened, reopened_jobs, conversation.id, FOLLOW_UP)
    assert after.request.subject == before.request.subject
    assert after.request.question == RESOLVED
    assert reopened.get(conversation.id).messages[-2].text == FOLLOW_UP


@pytest.mark.parametrize("switch", ["Now tell me about GT 20 Pro.", "I meant the GT 20 Pro, not the GT 30 Pro."])
def test_explicit_switch_and_correction_override_existing_subject(tmp_path, switch):
    conversations, jobs = setup(tmp_path / "jobs.sqlite3")
    conversation = conversations.create("Models")
    ask(conversations, jobs, conversation.id, f"Show {TARGET} specifications.")
    switched = ask(conversations, jobs, conversation.id, switch)
    assert switched.request.subject.label == OTHER
    assert TARGET not in switched.request.question and "GT 30 Pro" not in switched.request.question
    assert switched.request.subject.origin_message_id == conversations.get(conversation.id).messages[-2].id
    after = ask(conversations, jobs, conversation.id, FOLLOW_UP)
    assert after.request.subject == switched.request.subject
    assert OTHER in after.request.question


def test_ambiguous_reference_responds_in_conversation_without_enqueuing(tmp_path):
    conversations, jobs = setup(tmp_path / "jobs.sqlite3")
    app = FastAPI()
    app.include_router(conversation_router(conversations))
    client = TestClient(app)
    conversation = client.post("/v1/conversations", json={}).json()
    url = f"/v1/conversations/{conversation['id']}/messages"
    client.post(url, json={"text": f"Compare {TARGET} and {OTHER}."})
    response = client.post(url, json={"text": FOLLOW_UP})
    assert response.status_code == 201
    body = response.json()
    assert len(body["active_subjects"]) == 2
    assistant = body["messages"][-1]
    assert assistant["research_run_id"] is None
    assert assistant["status"] == "completed"
    assert TARGET in assistant["text"] and OTHER in assistant["text"]
    assert len(jobs.list_queued_jobs()) == 1


def test_active_subjects_are_isolated_and_deleted_with_the_conversation(tmp_path):
    conversations, jobs = setup(tmp_path / "jobs.sqlite3")
    a = conversations.create("A")
    b = conversations.create("B")
    ask(conversations, jobs, a.id, f"{TARGET} specifications")
    ask(conversations, jobs, b.id, f"{OTHER} specifications")
    assert ask(conversations, jobs, a.id, FOLLOW_UP).request.subject.label == TARGET
    assert ask(conversations, jobs, b.id, FOLLOW_UP).request.subject.label == OTHER
    conversations.update(a.id, deleted=True)
    with conversations.store.connection() as connection:
        assert conversations.store.subjects(connection, str(a.id)) == ()
    assert conversations.get(b.id).active_subjects[0].label == OTHER


@pytest.mark.parametrize(("label", "wrong"), [
    ("Python 3.12.1", "Python 3.12.2"),
    ("Node.js 20", "Node.js 22"),
    ("Acme Robotics", "Acme Foundation"),
    ("Device 8 Pro", "Device 8 Pro Max"),
])
def test_other_entity_types_and_exact_versions(tmp_path, label, wrong):
    conversations, jobs = setup(tmp_path / "jobs.sqlite3")
    conversation = conversations.create("Topic")
    ask(conversations, jobs, conversation.id, f"Tell me about {label}.")
    job = ask(conversations, jobs, conversation.id, "When was it introduced?")
    assert job.request.subject.label == label
    assert not valid_subject_query(f"{wrong} release date", job.request.subject)
    assert valid_subject_query(f"{label} release date", job.request.subject)


def test_target_is_retained_when_follow_up_mentions_a_secondary_named_thing(tmp_path):
    conversations, jobs = setup(tmp_path / "jobs.sqlite3")
    conversation = conversations.create("Compatibility")
    initial = "Does python 3.12 not support this dependency?"
    start = ask(conversations, jobs, conversation.id, initial)
    assert start.request.question == initial
    assert start.request.subject.label == "python 3.12"
    next_job = ask(conversations, jobs, conversation.id, "Can it install NumPy?")
    assert next_job.request.question == "Can python 3.12 install NumPy?"
    assert next_job.request.subject == start.request.subject


class WrongPlanner:
    def generate(self, request):
        self.context = json.loads(request.messages[-1].content)
        return ModelResponse(provider="fixture", model="fixture", finish_reason="stop", text=json.dumps({
            "title": "GT 20 Pro charging",
            "tasks": [{"question": "How much charging does GT 20 Pro support?",
                       "queries": [f"{OTHER} charging 45W"]}],
        }))


def test_plan_rejects_other_model_and_uses_only_the_resolved_question():
    request = ResearchRequest(question=RESOLVED, original_question=FOLLOW_UP,
                              subject=ResearchSubject(label=TARGET, origin_message_id=uuid4()),
                              prior_user_questions=(f"{OTHER} specs",))
    planner = WrongPlanner()
    plan = plan_research(request, planner)
    assert planner.context["required_subject"] == TARGET
    assert "prior_user_questions" not in planner.context
    assert plan.subject_guard_applied and TARGET in plan.title
    assert all(TARGET in query and "20" not in query and "45W" not in query for query in plan.search_queries)


def test_real_job_uses_guarded_searches_and_excludes_wrong_passages(tmp_path, monkeypatch):
    from app import execution

    conversations, jobs = setup(tmp_path / "jobs.sqlite3")
    conversation = conversations.create("Specifications")
    ask(conversations, jobs, conversation.id, f"{TARGET} specifications")
    follow_up = ask(conversations, jobs, conversation.id, FOLLOW_UP)
    queries = []
    source_context = []
    correct = f"The {TARGET} supports 45W wired charging under the specified conditions."
    wrong = f"The {OTHER} supports an unrelated charging configuration at 99W."

    class EngineModel(WrongPlanner):
        def generate(self, request):
            context = json.loads(request.messages[-1].content)
            if "existing_queries" in context:
                return ModelResponse(provider="fixture", model="fixture", finish_reason="stop",
                                     text=json.dumps({"queries": [f"{OTHER} charging"]}))
            if "sources" in context:
                source_context.append(context)
                identifiers = [item["id"] for source in context["sources"] for item in source["passages"]]
                return ModelResponse(provider="fixture", model="fixture", finish_reason="stop",
                                     text=json.dumps({"findings": [{"passage_ids": identifiers}]}))
            if "claims" in context:
                assert context["required_subject"] == TARGET
                return ModelResponse(provider="fixture", model="fixture", finish_reason="stop",
                                     text=json.dumps({"answer": correct, "claim_ids": ["claim-1"]}))
            return super().generate(request)

    class Search:
        def search(self, request):
            queries.append(request.query)
            return [
                {"url": "https://example.org/gt-20-pro", "title": OTHER, "provider": "fixture"},
                {"url": "https://example.org/gt-30-pro", "title": TARGET, "provider": "fixture"},
            ]

    def fetch(self, url, **kwargs):
        return Source(url=url, title=TARGET if "30" in url else OTHER,
                      extracted_text=(f"{wrong} {correct}" if "30" in url else wrong))

    monkeypatch.setattr(execution, "load_model_settings", lambda: Settings(
        _env_file=None, model_provider="ollama", model_name="fixture", research_max_follow_up_searches=1,
    ))
    monkeypatch.setattr(execution, "get_configured_model_provider", lambda _: EngineModel())
    monkeypatch.setattr(execution, "get_configured_provider", lambda _: Search())
    monkeypatch.setattr(execution.WebpageFetcher, "fetch", fetch)

    result = jobs.run_job(follow_up.job_id)
    assert queries and all(TARGET in query and "20 Pro" not in query for query in queries)
    assert result.result.sources[0].title == TARGET
    assert len(result.result.sources) == 1
    assert any(item.status == "subject_mismatch" for item in result.result.research_debug.fetches)
    assert any(event.stage == "context" and event.query == RESOLVED for event in result.progress.events)
    assert len(source_context) == 1 and wrong not in json.dumps(source_context)
    citation, = result.result.synthesis.citations
    assert citation.excerpt == correct
    assert "99W" not in result.result.answer and "20 Pro" not in result.result.answer


def test_measurement_question_selects_attributed_numbers_over_general_specs():
    from app.evidence import _candidate_passages

    subject = ResearchSubject(label=TARGET, origin_message_id=uuid4())
    correct = f"The {TARGET} offers 45W wired and 30W wireless charging."
    source = Source(
        url="https://example.org/gt-30-pro", title=TARGET, source_id="target",
        extracted_text=f"The {TARGET} supports fast charging. An accessory offers 55W charging. {correct}",
    )
    candidates = _candidate_passages(RESOLVED, [source], subject)
    assert [item.text for item in candidates.values()] == [correct]
