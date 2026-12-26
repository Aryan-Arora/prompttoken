import json
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from toksnip_sdk import Compressor, ToksnipError, pricing, proxy

LONG = "Please kindly read the following carefully. " * 30


class FakeToksnip:
    def __init__(self, fail=False):
        self.fail, self.seen = fail, []

    def compress(self, text, **options):
        self.seen.append(text)
        if self.fail:
            raise ToksnipError("down")
        return {"compressed": "SHORT", "removed": ["kindly"], "tokens": {"gpt-4o": {"before": 1000, "after": 200}}}


class Upstream:
    """A fake provider that records requests and answers like OpenAI (JSON) or Anthropic (a stream)."""

    def __init__(self):
        self.requests = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                outer.requests.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}, "body": body})
                if self.path.startswith("/v1/messages"):
                    events = [
                        {"type": "message_start", "message": {"usage": {
                            "input_tokens": 100, "cache_read_input_tokens": 4000, "cache_creation_input_tokens": 0}}},
                        {"type": "message_delta", "usage": {"output_tokens": 7}},
                    ]
                    data = b"".join(b"event: x\ndata: " + json.dumps(e).encode() + b"\n\n" for e in events)
                    ctype = "text/event-stream"
                    status = 200
                elif self.path.startswith("/v1/fail"):
                    data, ctype, status = b'{"error":{"message":"bad key"}}', "application/json", 401
                else:
                    data = json.dumps({"id": "x", "usage": {"prompt_tokens": 3000,
                                                            "prompt_tokens_details": {"cached_tokens": 2048}}}).encode()
                    ctype, status = "application/json", 200
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("x-request-id", "req_1")
                self.end_headers()
                self.wfile.write(data)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"


@pytest.fixture
def setup(monkeypatch, tmp_path):
    up = Upstream()
    monkeypatch.setitem(proxy.UPSTREAMS, "openai", up.url)
    monkeypatch.setitem(proxy.UPSTREAMS, "anthropic", up.url)
    fake = FakeToksnip()
    squeeze = Compressor(fake, audit_log=str(tmp_path / "audit.jsonl"))
    server = proxy.serve(squeeze, port=0, quiet=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield up, fake, squeeze, f"http://127.0.0.1:{server.server_port}", tmp_path
    server.shutdown()
    up.server.shutdown()


def post(url, payload, headers=None):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return resp.status, dict(resp.headers), resp.read()


def wait_for_usage(squeeze):
    """The proxy counts usage just after it has sent the last byte, so the reply can arrive first."""
    deadline = time.monotonic() + 5
    while not squeeze.stats.dollars_saved_cache and time.monotonic() < deadline:
        time.sleep(0.01)


def test_openai_chat_is_compressed_and_forwarded_with_the_callers_key(setup):
    up, fake, squeeze, base, tmp = setup
    status, headers, body = post(base + "/openai/v1/chat/completions", {"model": "gpt-5", "messages": [
        {"role": "system", "content": LONG},
        {"role": "user", "content": LONG},
    ]}, {"Authorization": "Bearer sk-test"})
    assert status == 200 and json.loads(body)["id"] == "x" and headers["x-request-id"] == "req_1"
    sent = up.requests[0]
    assert sent["path"] == "/v1/chat/completions" and sent["headers"]["authorization"] == "Bearer sk-test"
    messages = json.loads(sent["body"])["messages"]
    assert messages[0]["content"] == LONG and messages[1]["content"] == "SHORT"
    wait_for_usage(squeeze)
    stats = json.loads(urllib.request.urlopen(base + "/toksnip/stats").read())
    assert stats["tokens_saved"] == 800 and stats["cached_tokens"] == 2048
    # gpt-5: 800 tokens * $1.25/M from compression, 2048 * ($1.25 - $0.125)/M from the cache
    assert stats["dollars_saved"]["compression"] == pytest.approx(0.001)
    assert stats["dollars_saved"]["cache"] == pytest.approx(2048 * 1.125 / 1e6)
    audit = [json.loads(l) for l in (tmp / "audit.jsonl").read_text().splitlines()]
    assert audit[0]["removed"] == ["kindly"] and audit[0]["model"] == "gpt-5" and len(audit[0]["original_sha256"]) == 64


def test_anthropic_stream_passes_through_and_cache_reads_are_counted(setup):
    up, fake, squeeze, base, _ = setup
    status, headers, body = post(base + "/anthropic/v1/messages", {
        "model": "claude-sonnet-5-5", "stream": True, "system": LONG,
        "messages": [{"role": "user", "content": [{"type": "text", "text": LONG}]}]},
        {"x-api-key": "sk-ant-test", "anthropic-version": "2023-06-01"})
    assert status == 200 and b"message_start" in body and headers["Content-Type"] == "text/event-stream"
    sent = json.loads(up.requests[0]["body"])
    assert sent["system"] == LONG and sent["messages"][0]["content"][0]["text"] == "SHORT"
    assert up.requests[0]["headers"]["x-api-key"] == "sk-ant-test"
    wait_for_usage(squeeze)
    assert squeeze.stats.cached_tokens == 4000 and squeeze.stats.provider_input_tokens == 4100


def test_provider_errors_pass_through_unchanged(setup):
    _, _, _, base, _ = setup
    with pytest.raises(urllib.error.HTTPError) as err:
        post(base + "/openai/v1/fail", {"model": "gpt-5"})
    assert err.value.code == 401 and b"bad key" in err.value.read()


def test_unknown_paths_are_refused(setup):
    _, _, _, base, _ = setup
    with pytest.raises(urllib.error.HTTPError) as err:
        post(base + "/elsewhere/v1/chat/completions", {})
    assert err.value.code == 404


def test_cache_aware_leaves_earlier_turns_and_cache_markers_alone():
    fake = FakeToksnip()
    squeeze = Compressor(fake)
    out = squeeze.openai_chat([
        {"role": "user", "content": LONG}, {"role": "assistant", "content": "ok"},
        {"role": "user", "content": LONG},
    ])
    assert [m["content"] for m in out] == [LONG, "ok", "SHORT"]
    out = squeeze.anthropic([
        {"role": "user", "content": [{"type": "text", "text": LONG, "cache_control": {"type": "ephemeral"}}]},
        {"role": "user", "content": LONG},
    ])
    assert out[0]["content"][0]["text"] == LONG and out[1]["content"] == "SHORT"
    everything = Compressor(fake, cache_aware=False).openai_chat([
        {"role": "user", "content": LONG}, {"role": "assistant", "content": "ok"}, {"role": "user", "content": LONG}])
    assert [m["content"] for m in everything] == ["SHORT", "ok", "SHORT"]


def test_responses_api_input():
    squeeze = Compressor(FakeToksnip())
    assert squeeze.openai_responses(LONG) == "SHORT"
    items = squeeze.openai_responses([{"role": "user", "content": [{"type": "input_text", "text": LONG}]}])
    assert items[0]["content"][0]["text"] == "SHORT"


def test_routes():
    assert proxy.route("/openai/v1/chat/completions?x=1") == ("openai", "/v1/chat/completions?x=1", "chat")
    assert proxy.route("/openai/v1/responses") == ("openai", "/v1/responses", "responses")
    assert proxy.route("/anthropic/v1/messages") == ("anthropic", "/v1/messages", "messages")
    assert proxy.route("/anthropic/v1/messages/count_tokens")[2] is None
    assert proxy.route("/openai/v1/models") == ("openai", "/v1/models", None)


def test_prices(monkeypatch):
    assert pricing.price_for("gpt-5-2026-08-07") == (1.25, 0.125)
    assert pricing.price_for("gpt-5-mini") == (0.25, 0.025)
    assert pricing.price_for("gpt-5.5") is None  # a different model, not gpt-5
    monkeypatch.setenv("TOKSNIP_PRICES", json.dumps({"gpt-5.5": [5, None]}))
    assert pricing.price_for("gpt-5.5") == (5.0, None)


def test_backend_uses_the_same_price_table():
    import pathlib, re
    backend = pathlib.Path(__file__).resolve().parents[3] / "backend" / "app" / "pricing.py"
    if not backend.exists():
        pytest.skip("backend not in this checkout")
    ours = pathlib.Path(pricing.__file__).read_text()
    table = lambda text: re.search(r"PRICES = \{(.*?)\n\}", text, re.S).group(1)
    assert table(ours) == table(backend.read_text())
