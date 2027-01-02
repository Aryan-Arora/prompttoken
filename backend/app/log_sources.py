"""Pull logs straight from where they live and compact them, so nobody has to copy and paste.

    toksnip-logs loki     --url https://logs.example.com --query '{app="api"} |= "error"' --since 1h
    toksnip-logs datadog  --query 'service:api status:error' --since 30m
    toksnip-logs otel-receive --port 4318        # an OTLP/HTTP logs endpoint; GET /compact for the result
    toksnip-logs otlp-file collector-output.json # what the OpenTelemetry Collector's file exporter wrote
    toksnip-logs file app.log                    # or - for stdin: kubectl logs ... | toksnip-logs file -

The compacted text goes to stdout and a one-line summary to stderr. Credentials come from the
environment and are only sent to the service they belong to:

    Loki      LOKI_TOKEN (bearer), or LOKI_USER and LOKI_PASSWORD (basic, e.g. Grafana Cloud), LOKI_ORG_ID
    Datadog   DD_API_KEY and DD_APP_KEY, DD_SITE (default datadoghq.com; e.g. datadoghq.eu, us5.datadoghq.com)

The same fetchers back the MCP tools `loki_logs_compressed` and `datadog_logs_compressed`.
"""
import argparse
import base64
import ipaddress
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_LINES = 50_000
LOG_MAX_CHARACTERS = 2_000_000  # the same cap as the MCP server's log tools


class SourceError(RuntimeError):
    pass


def parse_since(value: str) -> int:
    """'90s', '30m', '1h', '2d' -> seconds."""
    found = re.fullmatch(r"\s*(\d+)\s*([smhd])\s*", str(value or ""))
    if not found:
        raise SourceError("Use a duration like 30m, 1h or 2d.")
    seconds = int(found.group(1)) * {"s": 1, "m": 60, "h": 3600, "d": 86400}[found.group(2)]
    if not 0 < seconds <= 30 * 86400:
        raise SourceError("The time window must be between 1 second and 30 days.")
    return seconds


def _http_json(url, *, data=None, headers=None, method=None, timeout=30):
    request = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read()[:300].decode("utf-8", "replace")
        raise SourceError(f"{urllib.parse.urlsplit(url).netloc} answered {exc.code}: {detail}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise SourceError(f"Could not reach {urllib.parse.urlsplit(url).netloc}: {exc}") from exc


def _iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


# --- Loki -----------------------------------------------------------------------------------------

def loki_lines(url, query, since_seconds, limit=5000, now=None, env=None):
    env = os.environ if env is None else env
    if not url:
        raise SourceError("Pass --url (or set LOKI_URL).")
    end = now or time.time()
    params = urllib.parse.urlencode({
        "query": query, "start": int((end - since_seconds) * 1e9), "end": int(end * 1e9),
        "limit": min(int(limit), MAX_LINES), "direction": "backward",
    })
    headers = {"Accept": "application/json"}
    if env.get("LOKI_TOKEN"):
        headers["Authorization"] = f"Bearer {env['LOKI_TOKEN']}"
    elif env.get("LOKI_USER"):
        pair = f"{env['LOKI_USER']}:{env.get('LOKI_PASSWORD', '')}".encode()
        headers["Authorization"] = "Basic " + base64.b64encode(pair).decode()
    if env.get("LOKI_ORG_ID"):
        headers["X-Scope-OrgID"] = env["LOKI_ORG_ID"]
    reply = _http_json(f"{url.rstrip('/')}/loki/api/v1/query_range?{params}", headers=headers)
    streams = (reply.get("data") or {}).get("result") or []
    # Label sets that differ between streams go in front of each line, so lines stay attributable.
    varying = set()
    if len(streams) > 1:
        keys = set().union(*(s.get("stream", {}).keys() for s in streams))
        varying = {k for k in keys if len({s.get("stream", {}).get(k) for s in streams}) > 1}
    entries = []
    for s in streams:
        labels = s.get("stream", {})
        prefix = " ".join(f"{k}={labels[k]}" for k in sorted(varying) if k in labels)
        for ts, line in s.get("values", []):
            entries.append((int(ts), f"[{prefix}] {line}" if prefix else line))
    entries.sort(key=lambda e: e[0])
    return [line for _, line in entries]


# --- Datadog --------------------------------------------------------------------------------------

def datadog_lines(query, since_seconds, limit=5000, env=None):
    env = os.environ if env is None else env
    if not (env.get("DD_API_KEY") and env.get("DD_APP_KEY")):
        raise SourceError("Set DD_API_KEY and DD_APP_KEY.")
    site = env.get("DD_SITE", "datadoghq.com")
    if not re.fullmatch(r"[a-z0-9.-]+\.(com|eu)", site):
        raise SourceError("DD_SITE looks wrong; use e.g. datadoghq.com or datadoghq.eu.")
    url = f"https://api.{site}/api/v2/logs/events/search"
    headers = {"DD-API-KEY": env["DD_API_KEY"], "DD-APPLICATION-KEY": env["DD_APP_KEY"],
               "Content-Type": "application/json", "Accept": "application/json"}
    limit = min(int(limit), MAX_LINES)
    lines, cursor = [], None
    while len(lines) < limit:
        body = {"filter": {"query": query, "from": f"now-{since_seconds}s", "to": "now"},
                "sort": "timestamp", "page": {"limit": min(1000, limit - len(lines))}}
        if cursor:
            body["page"]["cursor"] = cursor
        reply = _http_json(url, data=json.dumps(body).encode(), headers=headers, method="POST")
        for item in reply.get("data") or []:
            a = item.get("attributes") or {}
            parts = [a.get("timestamp", ""), (a.get("status") or "").upper(), a.get("service") or "",
                     a.get("host") or "", (a.get("message") or "").replace("\n", " ")]
            lines.append(" ".join(p for p in parts if p))
        cursor = ((reply.get("meta") or {}).get("page") or {}).get("after")
        if not cursor or not reply.get("data"):
            break
    return lines


# --- OpenTelemetry (OTLP/JSON) --------------------------------------------------------------------

def _any_value(value):
    if not isinstance(value, dict):
        return "" if value is None else str(value)
    for key in ("stringValue", "intValue", "doubleValue", "boolValue"):
        if key in value:
            return str(value[key])
    if "kvlistValue" in value:
        return json.dumps({kv.get("key"): _any_value(kv.get("value")) for kv in value["kvlistValue"].get("values", [])})
    if "arrayValue" in value:
        return json.dumps([_any_value(v) for v in value["arrayValue"].get("values", [])])
    return ""


def otlp_lines(payload):
    """Lines from an OTLP/JSON ExportLogsServiceRequest: time, severity, service, body, a few attributes."""
    out = []
    for resource_logs in payload.get("resourceLogs") or []:
        attrs = {a.get("key"): _any_value(a.get("value")) for a in (resource_logs.get("resource") or {}).get("attributes", [])}
        service = attrs.get("service.name", "")
        for scope_logs in resource_logs.get("scopeLogs") or []:
            for record in scope_logs.get("logRecords") or []:
                ns = int(record.get("timeUnixNano") or record.get("observedTimeUnixNano") or 0)
                stamp = _iso(ns / 1e9) if ns else ""
                severity = record.get("severityText") or ""
                extra = " ".join(f"{a.get('key')}={_any_value(a.get('value'))}" for a in record.get("attributes", [])[:6])
                body = _any_value(record.get("body")).replace("\n", " ")
                out.append(" ".join(p for p in (stamp, severity, service, body, extra) if p))
    return out


def otlp_file_lines(text):
    """The Collector's file exporter writes one JSON request per line."""
    lines = []
    for raw in text.splitlines():
        raw = raw.strip()
        if raw:
            try:
                lines.extend(otlp_lines(json.loads(raw)))
            except ValueError as exc:
                raise SourceError(f"Not OTLP JSON: {exc}") from exc
    return lines


class OtlpReceiver:
    """Keeps the newest `keep` log lines sent to POST /v1/logs (OTLP/HTTP, JSON encoding)."""

    def __init__(self, keep=20_000):
        self.lines = deque(maxlen=keep)
        self.lock = threading.Lock()

    def handler(self, compact_fn):
        receiver = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self, status, body, ctype="application/json"):
                data = body.encode() if isinstance(body, str) else body
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_POST(self):
                if urllib.parse.urlsplit(self.path).path != "/v1/logs":
                    return self._send(404, '{"error":"POST OTLP logs to /v1/logs"}')
                if "json" not in (self.headers.get("Content-Type") or ""):
                    return self._send(415, '{"error":"Use the OTLP/HTTP JSON encoding (encoding: json)"}')
                length = int(self.headers.get("Content-Length") or 0)
                try:
                    lines = otlp_lines(json.loads(self.rfile.read(min(length, 20 * 1024 * 1024))))
                except ValueError:
                    return self._send(400, '{"error":"bad JSON"}')
                with receiver.lock:
                    receiver.lines.extend(lines)
                self._send(200, "{}")  # an empty ExportLogsServiceResponse: everything accepted

            def _from_a_website(self):
                """A page open in a browser can send requests here too, so the logs are not for it."""
                if self.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site"):
                    return True
                if not ipaddress.ip_address(self.server.server_address[0]).is_loopback:
                    return False  # opened to the network on purpose, under whatever name it has there
                host = urllib.parse.urlsplit("//" + (self.headers.get("Host") or "")).hostname
                return host not in (None, "localhost", "127.0.0.1", "::1", "host.docker.internal")

            def do_GET(self):
                if self._from_a_website():
                    return self._send(403, '{"error":"Open this address directly, not from a website"}')
                parts = urllib.parse.urlsplit(self.path)
                query = urllib.parse.parse_qs(parts.query)
                with receiver.lock:
                    text = "\n".join(receiver.lines)
                if parts.path == "/raw":
                    return self._send(200, text, "text/plain; charset=utf-8")
                if parts.path == "/compact":
                    level = (query.get("level") or ["medium"])[0]
                    if level not in ("light", "medium", "aggressive"):
                        level = "medium"
                    return self._send(200, compact_fn(text, level) if text else "", "text/plain; charset=utf-8")
                if parts.path == "/clear":
                    with receiver.lock:
                        receiver.lines.clear()
                    return self._send(200, "{}")
                self._send(404, '{"error":"GET /compact, /raw or /clear"}')

        return Handler


# --- Compaction -----------------------------------------------------------------------------------

def compact_lines(lines, level="medium"):
    """(compacted text, token counts) for log lines, with the same engine as everywhere else."""
    from . import services

    text = "\n".join(lines)[-LOG_MAX_CHARACTERS:] or "(no log lines in this window)"
    result = services.compress_prompt(text, tokenizer_ids=["gpt-4o"], method="logs", level=level,
                                      max_characters=LOG_MAX_CHARACTERS)
    return result["compressed"], result["tokens"]["gpt-4o"]


def _summary(label, n_lines, counts):
    saved = counts["before"] - counts["after"]
    pct = round(100 * saved / counts["before"]) if counts["before"] else 0
    return f"[toksnip] {label}: {n_lines:,} lines, {counts['before']:,} -> {counts['after']:,} tokens ({pct}% saved)"


def notes(lines, compacted, limit=None):
    """What to know before trusting the result: whether every error is still there, and whether the
    service had more lines than were fetched."""
    from . import logs

    if not lines:
        return ["No lines matched. Check the query, or look further back with a longer time window."]
    out = []
    check = logs.error_check("\n".join(lines), compacted)
    if check["found"]:
        out.append(f"Checked: {check['kept']:,} of {check['found']:,} different warnings and errors are in the output.")
    if limit and len(lines) >= min(limit, MAX_LINES):
        out.append(f"Stopped at {len(lines):,} lines, so some lines in this window were not fetched. "
                   "Narrow the query or the time window to cover all of it.")
    return out


def cli(argv=None):
    parser = argparse.ArgumentParser(prog="toksnip-logs", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="source", required=True)
    for name in ("loki", "datadog", "file", "otlp-file", "otel-receive"):
        p = sub.add_parser(name)
        p.add_argument("--level", default="medium", choices=("light", "medium", "aggressive"))
        if name in ("loki", "datadog"):
            p.add_argument("--query", required=True)
            p.add_argument("--since", default="1h", help="time window, e.g. 15m, 1h, 2d (default 1h)")
            p.add_argument("--limit", type=int, default=5000, help="most lines to fetch (default 5000)")
        if name == "loki":
            p.add_argument("--url", default=os.getenv("LOKI_URL"), help="Loki base URL (or LOKI_URL)")
        if name in ("file", "otlp-file"):
            p.add_argument("path", help="file to read, or - for stdin")
        if name == "otel-receive":
            p.add_argument("--host", default="127.0.0.1")
            p.add_argument("--port", type=int, default=4318)
            p.add_argument("--keep", type=int, default=20_000, help="newest lines kept (default 20000)")
    args = parser.parse_args(argv)
    # Terminal output only: hide the "PyTorch was not found" notice, which reads like an error.
    os.environ.setdefault("TRANSFORMERS_NO_ADVISORY_WARNINGS", "1")

    if args.source == "otel-receive":
        receiver = OtlpReceiver(args.keep)
        server = ThreadingHTTPServer((args.host, args.port),
                                     receiver.handler(lambda text, level: compact_lines(text.split("\n"), level)[0]))
        where = f"http://{args.host}:{server.server_port}"
        print(f"toksnip-logs: OTLP/HTTP JSON logs at {where}/v1/logs; compacted at {where}/compact", file=sys.stderr)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        return 0
    try:
        if args.source == "loki":
            lines = loki_lines(args.url, args.query, parse_since(args.since), args.limit)
        elif args.source == "datadog":
            lines = datadog_lines(args.query, parse_since(args.since), args.limit)
        else:
            text = sys.stdin.read() if args.path == "-" else open(args.path, encoding="utf-8", errors="replace").read()
            lines = otlp_file_lines(text) if args.source == "otlp-file" else text.splitlines()
    except (SourceError, OSError) as exc:
        print(f"toksnip-logs: {exc}", file=sys.stderr)
        return 1
    compacted, counts = compact_lines(lines, args.level)
    print(_summary(args.source, len(lines), counts), file=sys.stderr)
    for note in notes(lines, compacted, getattr(args, "limit", None)):
        print(f"[toksnip] {note}", file=sys.stderr)
    print(compacted)
    return 0


if __name__ == "__main__":
    sys.exit(cli())
