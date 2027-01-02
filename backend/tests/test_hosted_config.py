import importlib
import os
import re
import sys
import tomllib
from pathlib import Path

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


def test_hosted_requirements_leave_out_the_model_packages():
    """They once pushed the bundle over Vercel's size limit, so every new server began by installing 66 packages."""
    backend = Path(__file__).resolve().parents[1]
    listed = (backend / "requirements.txt").read_text().splitlines()
    main_list = tomllib.loads((backend / "pyproject.toml").read_text())["project"]["dependencies"]
    names = {re.match(r"[\w.-]+", line).group().lower() for line in listed + main_list if line.strip()[:1].isalpha()}
    assert "fastapi" in names
    assert not names & {"transformers", "torch", "numpy", "llmlingua", "sentence-transformers", "datasets"}
