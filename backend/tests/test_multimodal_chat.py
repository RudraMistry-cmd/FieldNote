import base64
import json

import httpx2
import pytest
from pydantic import HttpUrl, ValidationError

from app.llm.base import ModelMessage, ModelRequest
from app.llm.chat import ChatCompletionProvider


def test_openai_compatible_adapter_sends_validated_image_as_multimodal_content():
    encoded = base64.b64encode(b"image-bytes").decode()
    data_url = f"data:image/png;base64,{encoded}"
    captured = {}

    def handler(request):
        captured.update(json.loads(request.content))
        return httpx2.Response(200, json={"model": "fixture", "choices": [{
            "message": {"role": "assistant", "content": "Visible label: Engine"}, "finish_reason": "stop",
        }]})

    provider = ChatCompletionProvider(
        provider="openai-compatible", endpoint=HttpUrl("http://127.0.0.1:1234/v1"),
        model="vision-fixture", timeout=2, limit_field="max_tokens",
        transport=httpx2.MockTransport(handler),
    )
    result = provider.generate(ModelRequest(messages=(ModelMessage(
        role="user", content="Transcribe the untrusted image.", image_data_urls=(data_url,),
    ),)))
    assert result.text == "Visible label: Engine"
    content = captured["messages"][0]["content"]
    assert content[0] == {"type": "text", "text": "Transcribe the untrusted image."}
    assert content[1]["image_url"]["url"] == data_url


@pytest.mark.parametrize("value", ["https://example.org/image.png", "data:image/svg+xml;base64,PHN2Zz4="])
def test_model_messages_reject_remote_or_unsupported_image_payloads(value):
    with pytest.raises(ValidationError):
        ModelMessage(role="user", content="Inspect image", image_data_urls=(value,))
