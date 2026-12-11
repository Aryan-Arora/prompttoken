import importlib
import os
import sys

from fastapi.testclient import TestClient


def test_vercel_uses_writable_tokenizer_caches(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.delenv("HF_HOME", raising=False)
    monkeypatch.delenv("TIKTOKEN_CACHE_DIR", raising=False)
    monkeypatch.setenv("TOKSNIP_VOCAB_DIR", "/nonexistent")  # no bundled vocabulary, as on Vercel today
    sys.modules.pop("app.tokenizers", None)

    module = importlib.import_module("app.tokenizers")

    assert os.environ["HF_HOME"].startswith("/tmp/")
    assert os.environ["TIKTOKEN_CACHE_DIR"].startswith("/tmp/")
    assert "gpt-4o" in module.SUPPORTED


def test_vercel_rejects_non_durable_benchmark_jobs(monkeypatch):
    from app.main import app

    monkeypatch.setenv("VERCEL", "1")
    response = TestClient(app).post("/benchmark", json={"task": "squad", "n": 5})

    assert response.status_code == 503
    assert "local-only" in response.json()["detail"]
