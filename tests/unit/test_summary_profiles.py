import json

import httpx
import pytest
from pydantic import SecretStr

from search_api.config import Settings
from search_api.factory import make_summarizer


@pytest.mark.parametrize("host", ["127.0.0.1", "host.docker.internal"])
async def test_qwen_uses_only_local_ollama_even_with_a_groq_key(host):
    def respond(request):
        assert str(request.url) == f"http://{host}:11434/api/chat"
        assert "authorization" not in request.headers
        body = json.loads(request.content)
        assert body["model"] == "nevis-qwen"
        assert json.loads(body["messages"][1]["content"]) == {"document": "Invoice"}
        output = json.dumps({"summary": "Invoice received.", "tags": ["invoice"]})
        return httpx.Response(200, json={"message": {"content": output}})

    settings = Settings(
        local_qwen=True,
        ollama_host=host,
        groq_api_key=SecretStr("private"),
        summary_max_input_chars=7,
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
        result = await make_summarizer(settings, http).summarize("Invoice and more")
    assert result.source == "llm" and result.tags == ["invoice"]


@pytest.mark.parametrize("error", ["network", "invalid", "timeout", "server"])
async def test_qwen_failure_stays_local(error):
    def respond(request):
        assert request.url.host == "127.0.0.1"
        if error == "network":
            raise httpx.ConnectError("unavailable")
        if error == "timeout":
            raise httpx.ReadTimeout("timeout")
        return httpx.Response(503 if error == "server" else 200, json={"message": {}})

    settings = Settings(local_qwen=True, groq_api_key=SecretStr("private"))
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
        result = await make_summarizer(settings, http).summarize("Deposit received.")
    assert result.source == "extractive" and result.tags == []


async def test_hosted_profile_uses_gpt_oss_and_without_a_key_extracts_offline():
    def respond(request):
        assert request.url.host == "api.groq.com"
        assert json.loads(request.content)["model"] == "openai/gpt-oss-20b"
        output = json.dumps({"summary": "Invoice received.", "tags": ["invoice"]})
        return httpx.Response(200, json={"choices": [{"message": {"content": output}}]})

    settings = Settings(local_qwen=False, groq_api_key=SecretStr("private"))
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
        result = await make_summarizer(settings, http).summarize("Invoice received.")
    assert result.source == "llm"
    offline = Settings(local_qwen=False, groq_api_key=SecretStr(""))
    assert (await make_summarizer(offline, None).summarize("Invoice.")).source == "extractive"


def test_cold_qwen_load_gets_a_longer_deadline_unless_configured(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SEARCH_API_SUMMARY_TIMEOUT_S", raising=False)
    assert Settings(local_qwen=True).generation_timeout_s == 30
    assert Settings(local_qwen=False).generation_timeout_s == 5
    assert Settings(local_qwen=True, summary_timeout_s=8).generation_timeout_s == 8
