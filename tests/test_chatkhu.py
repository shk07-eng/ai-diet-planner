import json
import httpx
import inspect
import pytest

from app.chatkhu import call_chatkhu
from app.llm import recommend_meals


BASE_URL = "https://factchat-cloud.mindlogic.ai/v1/gateway"
ENDPOINT = f"{BASE_URL}/chat/completions/"


def make_client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_chatkhu_reads_api_key_and_model_from_environment(monkeypatch):
    monkeypatch.setenv("FACTCHAT_API_KEY", "test-api-key")
    monkeypatch.setenv("FACTCHAT_MODEL", "configured-model")
    request_data = {}

    def handler(request):
        request_data["headers"] = request.headers
        request_data["json"] = json.loads(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    result = call_chatkhu("recommend food", http_client=make_client(handler))

    assert result == "ok"
    assert request_data["headers"]["authorization"] == "Bearer test-api-key"
    assert request_data["json"]["model"] == "configured-model"


def test_chatkhu_sends_official_url_headers_model_and_prompt(monkeypatch):
    monkeypatch.setenv("FACTCHAT_API_KEY", "key-for-request")
    monkeypatch.setenv("FACTCHAT_MODEL", "model-from-env")
    captured = {}

    def handler(request):
        captured["url"] = str(request.url)
        captured["headers"] = dict(request.headers)
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "answer"}}]})

    call_chatkhu("remaining calories: 500", http_client=make_client(handler))

    assert captured["url"] == ENDPOINT
    assert captured["headers"]["authorization"] == "Bearer key-for-request"
    assert captured["headers"]["content-type"] == "application/json"
    assert captured["body"]["model"] == "model-from-env"
    assert captured["body"]["messages"][-1] == {
        "role": "user",
        "content": "remaining calories: 500",
    }


def test_chatkhu_extracts_openai_compatible_message_content(monkeypatch):
    monkeypatch.setenv("FACTCHAT_API_KEY", "test-key")
    monkeypatch.setenv("FACTCHAT_MODEL", "test-model")

    client = make_client(
        lambda request: httpx.Response(
            200,
            json={"choices": [{"message": {"content": "{\"recommendations\": []}"}}]},
        )
    )

    assert call_chatkhu("prompt", http_client=client) == '{"recommendations": []}'


@pytest.mark.parametrize("error", [httpx.TimeoutException("timeout"), httpx.HTTPStatusError("bad", request=httpx.Request("POST", ENDPOINT), response=httpx.Response(500))])
def test_chatkhu_propagates_http_errors_for_existing_fallback(monkeypatch, error):
    monkeypatch.setenv("FACTCHAT_API_KEY", "test-key")
    monkeypatch.setenv("FACTCHAT_MODEL", "test-model")

    def handler(request):
        raise error

    with pytest.raises(type(error)):
        call_chatkhu("prompt", http_client=make_client(handler))


def test_chatkhu_does_not_expose_api_key_in_result_or_error(monkeypatch):
    secret = "super-secret-key"
    monkeypatch.setenv("FACTCHAT_API_KEY", secret)
    monkeypatch.setenv("FACTCHAT_MODEL", "test-model")

    def handler(request):
        return httpx.Response(401, text="unauthorized")

    with pytest.raises(httpx.HTTPStatusError) as caught:
        call_chatkhu("prompt", http_client=make_client(handler))

    assert secret not in str(caught.value)


def test_chatkhu_function_can_be_injected_into_recommend_meals():
    assert callable(call_chatkhu)
    assert "llm_call" in inspect.signature(recommend_meals).parameters
