import pytest
from fastapi.testclient import TestClient

from app import services, tokenizers
from app.main import app


@pytest.fixture
def offline(monkeypatch):
    def no_network(model):
        raise OSError("We couldn't connect to 'https://huggingface.co'")

    monkeypatch.setattr(tokenizers, "_hf_tokenizer", no_network)


def test_a_missing_tokenizer_gives_a_clear_message(offline):
    with pytest.raises(services.ServiceDependencyError) as caught:
        services.tokenize_prompt("hello", ["llama"])
    message = str(caught.value)
    assert "not on this computer" in message and "gpt-4o" in message and "prefetch" in message


def test_the_api_answers_503_and_the_bundled_tokenizer_still_works(offline):
    client = TestClient(app)
    missing = client.post("/tokenize", json={"text": "hello", "tokenizers": ["llama"]})
    assert missing.status_code == 503 and "not on this computer" in missing.json()["detail"]
    works = client.post("/tokenize", json={"text": "hello", "tokenizers": ["gpt-4o"]})
    assert works.status_code == 200


def test_compress_reports_the_same_clear_error(offline):
    with pytest.raises(services.ServiceDependencyError):
        services.compress_prompt("Please kindly do it.", tokenizer_ids=["llama"])


def test_mcp_passes_the_clear_message_to_the_model(offline):
    import asyncio

    from mcp import Client

    from app.mcp_server import mcp

    async def call():
        async with Client(mcp) as client:
            return await client.call_tool("analyze_prompt", {"text": "hi", "tokenizers": ["llama"]})

    result = asyncio.run(call())
    assert result.is_error and "not on this computer" in result.content[0].text


def test_analyze_offline_counts_with_what_it_has_and_names_the_rest(offline):
    client = TestClient(app)
    reply = client.post("/tokenize", json={"text": "hello", "tokenizers": ["gpt-4o", "llama"]})
    assert reply.status_code == 200
    body = reply.json()
    assert list(body["results"]) == ["gpt-4o"]
    assert "not on this computer" in body["unavailable"]["llama"]


def test_compress_offline_counts_with_what_it_has(offline):
    out = services.compress_prompt("Please kindly do it.", tokenizer_ids=["gpt-4o", "llama"])
    assert list(out["tokens"]) == ["gpt-4o"] and "llama" in out["unavailable_tokenizers"]
