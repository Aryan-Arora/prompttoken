"""The hosted LLMLingua-2 scorer: the API side (remote_ml) and the server side (ml_service)."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient

from app import ml_service, prose, ranker, remote_ml, services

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
                scores = ([1.0 if "Bristol" in p else 0.1 for p in body["passages"]] if self.path == "/relevance"
                          else [list(s) for s in fake_scores(body["text"])])
                data = json.dumps({"scores": scores}).encode()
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


DOCUMENT = ("The office kitchen was repainted in spring. The warehouse is in Bristol. "
            "Revenue was flat in the second year. The cafeteria menu changes every Monday.")
TOKEN = "t" * 20


def _use(monkeypatch, server):
    monkeypatch.setenv("TOKSNIP_ML_URL", server.url)
    monkeypatch.setenv("TOKSNIP_ML_TOKEN", TOKEN)


def _rank(level="aggressive", text=DOCUMENT):
    return services.compress_prompt(text, tokenizer_ids=["gpt-4o"], method="auto", level=level, query="Where are goods stored?")


def test_auto_uses_the_hosted_ranker_for_documents_at_aggressive_only(monkeypatch):
    server = ScoreServer()
    _use(monkeypatch, server)
    result = _rank()
    assert result["auto"]["ranker"] == "meaning" and "Bristol" in result["compressed"]
    assert len(server.calls) == 2 and server.calls[0][0] == "Bearer " + TOKEN  # question, then second hop
    assert server.calls[0][1]["query"] == "Where are goods stored?" and server.calls[0][1]["key"] == "ce12"
    assert _rank("medium")["auto"]["ranker"] == "words" and len(server.calls) == 2
    server.server.shutdown()


def test_a_slow_document_falls_back_without_switching_off_typed_prompts(monkeypatch):
    server = ScoreServer(delay=0.8)
    _use(monkeypatch, server)
    monkeypatch.setenv("TOKSNIP_ML_RANK_TIMEOUT", "0.5")
    assert _rank()["auto"]["ranker"] == "words"
    assert _rank()["auto"]["ranker"] == "words" and len(server.calls) == 1  # cooling down
    assert services.compress_prompt(PROMPT, tokenizer_ids=["gpt-4o"], method="auto")["auto"]["route"] == "lm"
    server.server.shutdown()


def test_a_very_long_document_is_not_sent_and_does_not_start_the_cool_down(monkeypatch):
    long = " ".join(f"Room {i} was cleaned on day {i * 7}." for i in range(450)) + " " + DOCUMENT
    server = ScoreServer()
    _use(monkeypatch, server)
    assert _rank(text=long)["auto"]["ranker"] == "words"
    assert server.calls == [] and _rank()["auto"]["ranker"] == "meaning"
    server.server.shutdown()


@pytest.mark.parametrize("scores", [[0.5], [0.5, 2.0], [0.5, float("nan")]])
def test_wrong_relevance_scores_are_refused(monkeypatch, scores):
    _use(monkeypatch, type("S", (), {"url": "http://unused"}))
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: __import__("io").BytesIO(json.dumps({"scores": scores}).encode()))
    with pytest.raises(OSError):
        remote_ml.relevance("ce12", "q", ["a", "b"])


def test_ml_service_ranks_with_the_token_and_limits_size(monkeypatch):
    monkeypatch.setenv("ML_SKIP_PRELOAD", "1")
    monkeypatch.setenv("ML_TOKEN", TOKEN)
    monkeypatch.setattr(ranker, "relevance", lambda key, query, passages: tuple(0.25 for _ in passages))
    body, headers = {"key": "ce12", "query": "q", "passages": ["a", "b"]}, {"Authorization": "Bearer " + TOKEN}
    with TestClient(ml_service.app) as client:
        assert client.post("/relevance", json=body).status_code == 401
        assert client.post("/relevance", json=body, headers=headers).json() == {"scores": [0.25, 0.25]}
        for bad in ({"key": "bge"}, {"passages": []}, {"passages": ["a"] * 401}, {"passages": ["a" * 60_001]}):
            assert client.post("/relevance", json={**body, **bad}, headers=headers).status_code == 422
