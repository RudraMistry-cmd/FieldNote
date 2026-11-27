import json

from app.adaptive import generate_follow_up_queries
from app.llm import ModelMessage, ModelRequest, ModelResponse
from app.models.research import ResearchRequest


class FollowUpModel:
    def __init__(self, text: str, finish_reason: str = "stop"):
        self.text = text
        self.finish_reason = finish_reason
        self.requests: list[ModelRequest] = []

    def generate(self, request: ModelRequest) -> ModelResponse:
        self.requests.append(request)
        return ModelResponse(
            text=self.text, provider="test", model="test", finish_reason=self.finish_reason,
        )


def test_follow_up_queries_are_bounded_and_do_not_repeat_existing_phrases():
    model = FollowUpModel(json.dumps({"queries": [
        "existing query", "official QR ordering documentation", "restaurant QR accessibility",
    ]}))

    queries = generate_follow_up_queries(
        ResearchRequest(question="Compare QR restaurant apps."), model,
        existing_queries=("existing query",), gaps=("existing query",),
    )

    assert queries == ("official QR ordering documentation", "restaurant QR accessibility")
    assert model.requests[0].response_format == "json_object"


def test_invalid_follow_up_completion_is_non_fatal():
    model = FollowUpModel("not JSON")

    assert generate_follow_up_queries(
        ResearchRequest(question="What happened?"), model,
        existing_queries=("timeline",), gaps=("timeline",),
    ) == ("timeline official documentation",)
