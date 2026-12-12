import json
from uuid import uuid4

import pytest

from app.llm import ModelProviderError, ModelRequest, ModelResponse
from app.models.research import ResearchRequest, ResearchSubject
from app.planning import ResearchPlanningError, plan_research, recover_simple_plan
from app.subjects import valid_subject_query


class StubModel:
    def __init__(self, response: str, finish_reason="stop"):
        self.result = ModelResponse(
            text=response, finish_reason=finish_reason, model="test", provider="stub",
        )
        self.requests: list[ModelRequest] = []

    def generate(self, request: ModelRequest) -> ModelResponse:
        self.requests.append(request)
        return self.result


def test_planning_preserves_question_and_deduplicates_query_order():
    source = ResearchRequest(question='Compare "SQLite" and PostgreSQL for a small team.')
    reply = {"title": "SQLite versus PostgreSQL", "tasks": [
        {"question": "How do they handle writes?", "queries": ["SQLite concurrency", "sqlite  concurrency"]},
        {"question": "How do they handle backups?", "queries": ["SQLite concurrency", "PostgreSQL backup docs"]},
    ]}
    model = StubModel("```json\n" + json.dumps(reply) + "\n```")
    plan = plan_research(source, model)

    assert plan.question == source.question
    assert plan.title == "SQLite versus PostgreSQL"
    assert len(plan.tasks) == 2
    assert plan.tasks[0].queries == ("SQLite concurrency",)
    assert plan.search_queries == ("SQLite concurrency", "PostgreSQL backup docs")
    (request,) = model.requests
    assert [message.role for message in request.messages] == ["system", "user"]
    assert json.loads(request.messages[1].content) == {"question": source.question}
    assert request.max_output_tokens == 1000
    assert request.response_format == "json_object"


def test_planner_checks_literal_and_likely_mainstream_interpretations_of_ambiguous_terms():
    model = StubModel(json.dumps({"title": "SQLite Journal Modes", "tasks": [
        {"question": "What does the literal SQLite WOL mode refer to?", "queries": ["SQLite WOL mode"]},
        {"question": "Could the question mean WAL mode?", "queries": ["SQLite WAL mode official documentation"]},
    ]}))

    plan = plan_research(ResearchRequest(question="Explain SQLite WOL mode and its behavior."), model)

    prompt = model.requests[0].messages[0].content.casefold()
    assert "literal wording" in prompt
    assert "mainstream term" in prompt
    assert "SQLite WOL mode" in plan.search_queries
    assert "SQLite WAL mode official documentation" in plan.search_queries


@pytest.mark.parametrize("language", ["kotlin", "python", "json", ""])
def test_planning_accepts_json_in_any_markdown_code_fence(language):
    payload = json.dumps({"tasks": [{"question": "Why?", "queries": ["why"]}]})
    fenced = f"```{language}\n{payload}\n```"

    plan = plan_research(ResearchRequest(question="Why?"), StubModel(fenced))

    assert plan.tasks[0].queries == ("why",)


@pytest.mark.parametrize("payload", [
    "plain text",
    json.dumps({"tasks": []}),
    json.dumps({"tasks": [{"question": "Why?", "queries": []}]}),
    json.dumps({"tasks": [{"question": "Why?", "queries": [" "]}]}),
    json.dumps({"tasks": [{"question": "Why?", "queries": ["https://example.org/unverified"]}]}),
    json.dumps({"tasks": [{"question": "Why?", "queries": ["one", "two", "three", "four"]}]}),
    json.dumps({"tasks": [{"question": str(index), "queries": ["what"]} for index in range(7)]}),
    json.dumps({"tasks": [{"question": "Why?", "queries": ["why"]}], "answer": "Made up"}),
])
def test_invalid_plans_are_explicit_failures(payload):
    with pytest.raises(ResearchPlanningError, match="invalid format") as error:
        plan_research(ResearchRequest(question="Why?"), StubModel(payload))
    assert error.value.response is not None
    assert error.value.response.text == payload


def test_repeated_tasks_and_truncated_plans_are_rejected():
    task = {"question": "What happened?", "queries": ["official timeline"]}
    question = ResearchRequest(question="What happened?")
    with pytest.raises(ResearchPlanningError, match="repeated"):
        plan_research(question, StubModel(json.dumps({"tasks": [task, task]})))
    with pytest.raises(ResearchPlanningError, match="before completing"):
        plan_research(question, StubModel(json.dumps({"tasks": [task]}), "length"))


def test_provider_failures_keep_the_original_category():
    class FailingModel:
        def generate(self, request: ModelRequest) -> ModelResponse:
            raise ModelProviderError("timeout", "The model endpoint timed out.")

    with pytest.raises(ModelProviderError) as error:
        plan_research(ResearchRequest(question="What happened?"), FailingModel())
    assert error.value.code == "timeout"


def test_planner_outage_recovers_long_explicit_url_api_comparison_as_bounded_facets():
    question = (
        "Using the official Python docs at https://docs.python.org/3/library/asyncio-task.html "
        "and https://docs.python.org/3/library/asyncio-task.html#asyncio.to_thread, compare "
        "asyncio.create_task and asyncio.to_thread: (1) which Context is copied or propagated "
        "when scheduled, and (2) does rebinding a ContextVar inside the task or thread change "
        "the caller's value after it completes? Cite exact source passages for both APIs."
    )

    plan = recover_simple_plan(ResearchRequest(question=question), None)

    assert plan is not None
    assert len(plan.tasks) == 4
    assert {task.question.split(" — ", 1)[0] for task in plan.tasks} == {
        "asyncio.create_task", "asyncio.to_thread",
    }
    assert all(len(task.queries) == 1 and len(task.queries[0]) <= 240 for task in plan.tasks)
    assert any("copied or propagated" in task.question for task in plan.tasks)
    assert any("rebinding" in task.question for task in plan.tasks)
    assert all("https://" not in query for task in plan.tasks for query in task.queries)


def test_planner_outage_preserves_resolved_subject_in_each_recovered_facet():
    question = (
        "What is cloud computing according to NIST SP 800-145? Give the exact definition and "
        "cite the physical PDF page. Use "
        "https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-145.pdf"
    )
    subject = ResearchSubject(label="NIST SP 800-145", origin_message_id=uuid4())

    plan = recover_simple_plan(ResearchRequest(question=question, subject=subject), None)

    assert plan is not None
    assert len(plan.tasks) == 2
    assert all(valid_subject_query(task.queries[0], subject) for task in plan.tasks)
    assert all("NIST SP 800-145" in task.queries[0] for task in plan.tasks)
