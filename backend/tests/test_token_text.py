"""Pasted transcripts are plain text. Byte tokens still need a readable display."""

import pytest
from fastapi.testclient import TestClient

from app import tokenizers
from app.main import app

client = TestClient(app)


@pytest.mark.parametrize("counter", ["gpt-4o", "gpt-3.5-4", "openai-harmony"])
def test_pasted_chat_markers_are_literal_in_all_three_tools(counter):
    marker = "<|endoftext|>"
    text = f"Please   explain {marker} and <|start|> in order to help."
    request = {"text": text, "tokenizers": [counter]}
    tokens = client.post("/tokenize", json=request)
    assert tokens.status_code == 200
    counted = tokens.json()["results"][counter]
    assert [piece["id"] for piece in counted["tokens"]] == tokenizers.load(counter).encode_ordinary(text)
    assert client.post("/lint", json={"text": text}).status_code == 200
    start = text.index(marker)
    compressed = client.post("/compress", json={
        **request, "protected_spans": [{"start": start, "end": start + len(marker)}],
    })
    assert compressed.status_code == 200
    result = compressed.json()
    assert result["tokens"][counter]["before"] == counted["count"]
    assert marker in result["compressed"]
    assert result["protected"] == {"total": 1, "intact": 1}


@pytest.mark.parametrize("counter", ["gpt-4o", "gpt-3.5-4", "openai-harmony", "llama"])
def test_split_characters_display_once_without_losing_token_ids(counter):
    text = "Explain 🌍 and 👩🏽‍💻.\t你好 नमस्ते\n\nCafé"
    result = tokenizers.tokenize(text, counter)
    tokenizer = tokenizers.load(counter)
    expected = tokenizer.encode(text, add_special_tokens=False).ids if counter == "llama" else tokenizer.encode(text)
    assert result["count"] == len(expected)
    assert [token["id"] for token in result["tokens"]] == expected
    assert "".join(token["text"] for token in result["tokens"]) == text
