"""The hosted LLMLingua-2 scorer: the API side (remote_ml) and the server side (ml_service)."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient

from app import ml_service, prose, remote_ml, services

PROMPT = ("Hi there! I hope you are doing well. Could you please basically write a short poem about the sea "
          "for my daughter, who really loves the ocean and wants to read it at school tomorrow morning?")


def fake_scores(text):
    """Keep-probabilities that favour long words: enough to make word pruning remove something."""
    out, i = [], 0
    for word in text.split(" "):
        out.append((i, i + len(word), min(1.0, len(word) / 6)))
        i += len(word) + 1
    return out


class ScoreServer:
    def __init__(self, delay=0.0, status=200):
        self.calls = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.calls.append((self.headers.get("Authorization"), body))
                time.sleep(delay)
                data = json.dumps({"scores": [list(s) for s in fake_scores(body["text"])]}).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    remote_ml.reset()
    yield
    remote_ml.reset()


def test_auto_uses_the_hosted_scorer_for_typed_prompts(monkeypatch):
    server = ScoreServer()
    monkeypatch.setenv("TOKSNIP_ML_URL", server.url)
    monkeypatch.setenv("TOKSNIP_ML_TOKEN", "t" * 20)
    result = services.compress_prompt(PROMPT, tokenizer_ids=["gpt-4o"], method="auto")
    assert result["auto"]["route"] == "lm" and "LLMLingua-2" in result["auto"]["reason"]
    assert server.calls[0][0] == "Bearer " + "t" * 20 and server.calls[0][1] == {"text": PROMPT}
    assert result["tokens"]["gpt-4o"]["after"] < result["tokens"]["gpt-4o"]["before"]
    server.server.shutdown()


def test_down_or_slow_server_falls_back_at_once_and_then_skips(monkeypatch):
    slow = ScoreServer(delay=2.0)
    monkeypatch.setenv("TOKSNIP_ML_URL", slow.url)
    monkeypatch.setenv("TOKSNIP_ML_TOKEN", "t" * 20)
    monkeypatch.setenv("TOKSNIP_ML_TIMEOUT", "0.5")
    started = time.monotonic()
    first = services.compress_prompt(PROMPT, tokenizer_ids=["gpt-4o"], method="auto")
    assert first["auto"]["route"] == "rules" and time.monotonic() - started < 1.9
    started = time.monotonic()
    second = services.compress_prompt(PROMPT, tokenizer_ids=["gpt-4o"], method="auto")
    assert second["auto"]["route"] == "rules" and time.monotonic() - started < 0.4  # cooling down
    assert len(slow.calls) == 1
    slow.server.shutdown()


def test_long_prompts_skip_the_server_without_pausing_it(monkeypatch):
    server = ScoreServer()
    monkeypatch.setenv("TOKSNIP_ML_URL", server.url)
    monkeypatch.setenv("TOKSNIP_ML_TOKEN", "t" * 20)
    notes = " ".join(f"Please mention stall number {i} near the start of the article." for i in range(200))
    assert len(notes) > remote_ml.MAX_CHARACTERS
    long = services.compress_prompt(notes, tokenizer_ids=["gpt-4o"], method="auto")
    assert long["auto"]["route"] == "rules" and "5,000 characters" in long["auto"]["reason"]
    assert server.calls == []
    short = services.compress_prompt(PROMPT, tokenizer_ids=["gpt-4o"], method="auto")
    assert short["auto"]["route"] == "lm" and len(server.calls) == 1  # no cool-down
    server.server.shutdown()


def test_bad_offsets_are_refused(monkeypatch):
    monkeypatch.setenv("TOKSNIP_ML_URL", "http://unused")
    monkeypatch.setenv("TOKSNIP_ML_TOKEN", "t" * 20)

    class Reply:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, *a):
            return json.dumps({"scores": [[0, 9999, 0.5]]}).encode()

    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: Reply())
    with pytest.raises(OSError):
        remote_ml.scorer("short")


def test_ml_service_needs_the_token_and_scores(monkeypatch):
    monkeypatch.setenv("ML_SKIP_PRELOAD", "1")
    monkeypatch.setattr(prose, "ll2_scorer", fake_scores)
    with TestClient(ml_service.app) as client:
        monkeypatch.delenv("ML_TOKEN", raising=False)
        assert client.post("/score", json={"text": "hi"}).status_code == 503
        monkeypatch.setenv("ML_TOKEN", "s" * 20)
        assert client.post("/score", json={"text": "hi"}).status_code == 401
        reply = client.post("/score", json={"text": "hello world"}, headers={"Authorization": "Bearer " + "s" * 20})
        assert reply.json() == {"scores": [[0, 5, 0.83333], [6, 11, 0.83333]]}
        assert client.get("/health").json()["status"] == "ok"
        assert client.post("/score", json={"text": ""}, headers={"Authorization": "Bearer " + "s" * 20}).status_code == 422
