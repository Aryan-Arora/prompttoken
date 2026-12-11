import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import pytest

from toksnip_sdk import Toksnip, ToksnipError, wrap_anthropic, wrap_openai

LONG = "Please kindly read the following carefully. " * 30


class FakeToksnip:
    def __init__(self, fail=False):
        self.fail, self.seen = fail, []

    def compress(self, text, **options):
        self.seen.append((text, options))
        if self.fail:
            raise ToksnipError("down")
        return {"compressed": text[:50], "tokens": {"gpt-4o": {"before": 100, "after": 20}}}


def fake_openai():
    sent = []
    completions = SimpleNamespace(create=lambda **kw: sent.append(kw) or "reply", other="kept")
    return SimpleNamespace(chat=SimpleNamespace(completions=completions), models="models"), sent


def test_openai_long_user_messages_are_compressed_and_others_untouched():
    client, sent = fake_openai()
    toksnip = FakeToksnip()
    wrapped = wrap_openai(client, toksnip, level="medium")
    reply = wrapped.chat.completions.create(model="m", messages=[
        {"role": "system", "content": LONG},
        {"role": "user", "content": LONG},
        {"role": "user", "content": "short"},
        {"role": "user", "content": [{"type": "text", "text": LONG}, {"type": "image_url", "image_url": {"url": "x"}}]},
    ])
    assert reply == "reply"
    messages = sent[0]["messages"]
    assert messages[0]["content"] == LONG and messages[2]["content"] == "short"
    assert messages[1]["content"] == LONG[:50] and messages[3]["content"][0]["text"] == LONG[:50]
    assert messages[3]["content"][1]["type"] == "image_url"
    assert toksnip.seen[0][1] == {"level": "medium"}
    assert wrapped.toksnip_stats.tokens_saved == 160 and wrapped.toksnip_stats.compressed == 2
    assert wrapped.models == "models" and wrapped.chat.completions.other == "kept"


def test_anthropic_wrapper_leaves_system_alone():
    sent = []
    client = SimpleNamespace(messages=SimpleNamespace(create=lambda **kw: sent.append(kw) or "ok"))
    wrapped = wrap_anthropic(client, FakeToksnip())
    wrapped.messages.create(model="m", system=LONG, messages=[{"role": "user", "content": LONG}])
    assert sent[0]["system"] == LONG and sent[0]["messages"][0]["content"] == LONG[:50]


def test_failures_pass_the_original_through_or_raise():
    client, sent = fake_openai()
    wrapped = wrap_openai(client, FakeToksnip(fail=True))
    wrapped.chat.completions.create(model="m", messages=[{"role": "user", "content": LONG}])
    assert sent[0]["messages"][0]["content"] == LONG and wrapped.toksnip_stats.errors == ["down"]
    strict = wrap_openai(client, FakeToksnip(fail=True), on_error="raise")
    with pytest.raises(ToksnipError):
        strict.chat.completions.create(model="m", messages=[{"role": "user", "content": LONG}])


def test_http_client_sends_the_key_and_reports_errors():
    calls = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            calls.append((self.path, self.headers["Authorization"], body))
            ok = self.headers["Authorization"] == "Bearer tks_good"
            payload = json.dumps({"compressed": "short", "tokens": {}} if ok else {"detail": "bad key"}).encode()
            self.send_response(200 if ok else 401)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        assert Toksnip("tks_good", base).compress("long text", level="light")["compressed"] == "short"
        assert calls[0][0] == "/v1/compress" and calls[0][2] == {"text": "long text", "method": "auto", "level": "light"}
        with pytest.raises(ToksnipError, match="401: bad key"):
            Toksnip("tks_bad", base).compress("long text")
    finally:
        server.shutdown()


def test_local_compression_with_the_installed_package():
    pytest.importorskip("app.services")
    from toksnip_sdk import LocalToksnip

    client, sent = fake_openai()
    wrapped = wrap_openai(client, LocalToksnip(), method="rules")
    wrapped.chat.completions.create(model="m", messages=[{"role": "user", "content": LONG}])
    assert len(sent[0]["messages"][0]["content"]) < len(LONG)
    assert wrapped.toksnip_stats.tokens_saved > 0
