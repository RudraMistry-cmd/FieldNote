import json

import pytest

from app.llm import ModelProviderError, ModelRequest, ModelResponse
from app.models.research import ResearchRequest
from app.planning import ResearchPlanningError, plan_research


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
    assert request.max_output_tokens == 1600
    assert request.response_format == "json_object"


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
