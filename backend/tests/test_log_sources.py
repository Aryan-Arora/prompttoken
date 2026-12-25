import base64
import json
import threading
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app import log_sources

NOISY = [f"2026-12-17T03:00:{i % 60:02d}Z INFO worker heartbeat ok seq={i}" for i in range(400)]
NOISY.insert(200, "2026-12-17T03:03:20Z ERROR db connection refused host=10.0.0.7")


class Fake:
    """A fake Loki and Datadog in one server."""

    def __init__(self):
        self.seen = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _json(self, payload):
                data = json.dumps(payload).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                outer.seen.append(("GET", self.path, {k.lower(): v for k, v in self.headers.items()}, None))
                base = 1_797_000_000_000_000_000
                self._json({"data": {"result": [
                    {"stream": {"app": "api", "pod": "a"}, "values": [[str(base + 2), "second"], [str(base), "first"]]},
                    {"stream": {"app": "api", "pod": "b"}, "values": [[str(base + 1), "middle"]]},
                ]}})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.seen.append(("POST", self.path, {k.lower(): v for k, v in self.headers.items()}, body))
                if body["page"].get("cursor") is None:
                    self._json({"data": [{"attributes": {"timestamp": "t1", "status": "error", "service": "api",
                                                         "host": "h", "message": "boom\nline2"}}],
                                "meta": {"page": {"after": "next"}}})
                else:
                    self._json({"data": [{"attributes": {"timestamp": "t2", "status": "info", "message": "ok"}}],
                                "meta": {"page": {}}})

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"


@pytest.fixture
def fake():
    server = Fake()
    yield server
    server.server.shutdown()


def test_parse_since():
    assert log_sources.parse_since("90s") == 90 and log_sources.parse_since("2d") == 172800
    for bad in ("", "1y", "0m", "31d"):
        with pytest.raises(log_sources.SourceError):
            log_sources.parse_since(bad)


def test_loki_sorts_lines_labels_streams_and_sends_auth(fake):
    lines = log_sources.loki_lines(fake.url, '{app="api"}', 3600, limit=10, now=2_000_000_000,
                                   env={"LOKI_USER": "u", "LOKI_PASSWORD": "p", "LOKI_ORG_ID": "7"})
    assert lines == ["[pod=a] first", "[pod=b] middle", "[pod=a] second"]  # by time; only differing labels
    method, path, headers, _ = fake.seen[0]
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(path).query)
    assert path.startswith("/loki/api/v1/query_range") and query["query"] == ['{app="api"}'] and query["limit"] == ["10"]
    assert headers["authorization"] == "Basic " + base64.b64encode(b"u:p").decode() and headers["x-scope-orgid"] == "7"


def test_datadog_pages_and_formats(monkeypatch, fake):
    real = log_sources._http_json
    monkeypatch.setattr(log_sources, "_http_json",
                        lambda url, **kw: real(url.replace("https://api.datadoghq.eu", fake.url), **kw))
    lines = log_sources.datadog_lines("service:api", 600, env={"DD_API_KEY": "k", "DD_APP_KEY": "a", "DD_SITE": "datadoghq.eu"})
    assert lines == ["t1 ERROR api h boom line2", "t2 INFO ok"]
    first = fake.seen[0]
    assert first[1] == "/api/v2/logs/events/search" and first[2]["dd-api-key"] == "k"
    assert first[3]["filter"] == {"query": "service:api", "from": "now-600s", "to": "now"}
    with pytest.raises(log_sources.SourceError):
        log_sources.datadog_lines("x", 60, env={})
    with pytest.raises(log_sources.SourceError):
        log_sources.datadog_lines("x", 60, env={"DD_API_KEY": "k", "DD_APP_KEY": "a", "DD_SITE": "evil.example/x"})


OTLP = {"resourceLogs": [{"resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "api"}}]},
                          "scopeLogs": [{"logRecords": [
                              {"timeUnixNano": "1797000000000000000", "severityText": "ERROR",
                               "body": {"stringValue": "payment failed"},
                               "attributes": [{"key": "order", "value": {"intValue": "42"}}]}]}]}]}


def test_otlp_json_lines_and_file():
    assert log_sources.otlp_lines(OTLP) == ["2026-12-11T14:40:00.000Z ERROR api payment failed order=42"]
    assert len(log_sources.otlp_file_lines(json.dumps(OTLP) + "\n\n" + json.dumps(OTLP))) == 2


def test_otel_receiver_end_to_end():
    receiver = log_sources.OtlpReceiver(keep=100)
    server = ThreadingHTTPServer(("127.0.0.1", 0), receiver.handler(lambda text, level: f"{level}:{len(text.splitlines())}"))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        req = urllib.request.Request(base + "/v1/logs", data=json.dumps(OTLP).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        assert urllib.request.urlopen(req).read() == b"{}"
        assert urllib.request.urlopen(base + "/compact?level=light").read() == b"light:1"
        assert b"payment failed" in urllib.request.urlopen(base + "/raw").read()
        proto = urllib.request.Request(base + "/v1/logs", data=b"\x0a", method="POST",
                                       headers={"Content-Type": "application/x-protobuf"})
        with pytest.raises(urllib.error.HTTPError) as err:
            urllib.request.urlopen(proto)
        assert err.value.code == 415
    finally:
        server.shutdown()


def test_compaction_keeps_the_error_and_shrinks_the_noise():
    compacted, counts = log_sources.compact_lines(NOISY)
    assert "connection refused" in compacted and counts["after"] < counts["before"] / 3


def test_cli_file(tmp_path, capsys):
    path = tmp_path / "app.log"
    path.write_text("\n".join(NOISY))
    assert log_sources.cli(["file", str(path)]) == 0
    out, err = capsys.readouterr()
    assert "connection refused" in out and err.startswith("[toksnip] file: 401 lines")


def test_mcp_tools_appear_only_when_configured():
    """In a fresh process each time: the tools are registered when the server module loads."""
    import os
    import subprocess
    import sys

    code = ("import asyncio; from app.mcp_server import mcp; "
            "print(sorted(t.name for t in asyncio.run(mcp.list_tools())))")
    base = {k: v for k, v in os.environ.items() if k not in ("LOKI_URL", "DD_API_KEY", "DD_APP_KEY")}
    run = lambda env: subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True,
                                     cwd=os.path.dirname(os.path.dirname(__file__)), timeout=120).stdout
    assert "loki_logs_compressed" not in run(base)
    both = run({**base, "LOKI_URL": "http://loki.test", "DD_API_KEY": "k", "DD_APP_KEY": "a"})
    assert "loki_logs_compressed" in both and "datadog_logs_compressed" in both


def test_notes_report_the_error_check_the_limit_and_an_empty_window():
    compacted, _ = log_sources.compact_lines(NOISY)
    assert log_sources.notes(NOISY, compacted, 5000) == [
        "Checked: 1 of 1 different warnings and errors are in the output."]
    assert "0 of 1" in log_sources.notes(NOISY, "nothing left", 5000)[0]
    assert "Stopped at 401 lines" in log_sources.notes(NOISY, compacted, 401)[1]
    assert log_sources.notes([], "", 5000)[0].startswith("No lines matched")
