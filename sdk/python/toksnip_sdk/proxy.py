"""A drop-in proxy: point an OpenAI or Anthropic client at it and long prompts are compressed on the way.

    toksnip-proxy                      # listens on http://127.0.0.1:8787
    export OPENAI_BASE_URL=http://127.0.0.1:8787/openai/v1
    export ANTHROPIC_BASE_URL=http://127.0.0.1:8787/anthropic

Any program or framework that lets you set the base URL works unchanged. The proxy runs on your
machine and forwards each request to the real provider with your own provider key (it reads the key
from the request like the provider would and never stores or logs it). It changes only these bodies:

    POST /openai/v1/chat/completions   messages
    POST /openai/v1/responses          input
    POST /anthropic/v1/messages        messages

Everything else (other endpoints, streaming replies, errors) passes through byte for byte.

Compression: with the `toksnip` package installed it runs on this machine and no prompt goes to
Toksnip (the default when it is available). Otherwise set TOKSNIP_API_KEY; `--hosted` always uses the hosted API.
Cache-aware by default: system prompts and earlier turns are left alone (see messages.py).

GET /toksnip/stats shows the tokens and estimated money saved since the proxy started.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from .client import LocalToksnip, Toksnip, ToksnipError
from .messages import Compressor

UPSTREAMS = {
    "openai": os.getenv("TOKSNIP_OPENAI_UPSTREAM", "https://api.openai.com"),
    "anthropic": os.getenv("TOKSNIP_ANTHROPIC_UPSTREAM", "https://api.anthropic.com"),
}
# Hop-by-hop headers (RFC 9110 7.6.1) and ones the proxy sets itself.
SKIP_REQUEST = {"host", "content-length", "connection", "keep-alive", "proxy-connection", "te", "trailer",
                "transfer-encoding", "upgrade", "accept-encoding"}
SKIP_RESPONSE = {"connection", "keep-alive", "transfer-encoding", "content-length", "content-encoding",
                 "trailer", "upgrade"}
MAX_BODY = 50 * 1024 * 1024


def route(path):
    """(provider, upstream path, body kind) for a request path, or (None, None, None)."""
    parts = urlsplit(path)
    for name in UPSTREAMS:
        prefix = f"/{name}"
        if parts.path == prefix or parts.path.startswith(prefix + "/"):
            rest = parts.path[len(prefix):] or "/"
            query = f"?{parts.query}" if parts.query else ""
            kind = None
            if name == "openai" and rest.rstrip("/").endswith("/chat/completions"):
                kind = "chat"
            elif name == "openai" and rest.rstrip("/").endswith("/responses"):
                kind = "responses"
            elif name == "anthropic" and rest.rstrip("/").endswith("/v1/messages"):
                kind = "messages"
            return name, rest + query, kind
    return None, None, None


def _usage_from_stream(chunk_lines):
    """Find the usage block in server-sent events (OpenAI final chunk, Anthropic message_start/delta)."""
    usage = {}
    for line in chunk_lines:
        if not line.startswith(b"data:"):
            continue
        try:
            event = json.loads(line[5:].strip())
        except ValueError:
            continue
        found = event.get("usage") or (event.get("message") or {}).get("usage") \
            or (event.get("response") or {}).get("usage")
        if isinstance(found, dict):
            usage.update({k: v for k, v in found.items() if v is not None})
    return usage


def make_handler(squeeze, quiet=False):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "toksnip-proxy"

        def log_message(self, fmt, *args):  # request lines only; never headers (keys) or bodies
            if not quiet:
                sys.stderr.write("toksnip-proxy: " + (fmt % args) + "\n")

        def _reply(self, status, payload):
            data = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path.rstrip("/") == "/toksnip/stats":
                return self._reply(200, squeeze.stats.as_dict())
            self._forward()

        def do_POST(self):
            self._forward()

        do_PUT = do_DELETE = do_PATCH = do_POST

        def _forward(self):
            provider, upstream_path, kind = route(self.path)
            if provider is None:
                return self._reply(404, {"error": "Use /openai/... or /anthropic/... (see toksnip-proxy --help)."})
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                return self._reply(413, {"error": "Request body too large for the proxy."})
            body = self.rfile.read(length) if length else None
            model = None
            if body and kind and self.command == "POST":
                try:
                    parsed = json.loads(body)
                    model = parsed.get("model") if isinstance(parsed, dict) else None
                    if isinstance(parsed, dict):
                        body = json.dumps(squeeze.body(kind, parsed), ensure_ascii=False).encode("utf-8")
                except ValueError:
                    pass  # not JSON: send it on unchanged and let the provider answer
                except ToksnipError as exc:  # on_error="raise"
                    return self._reply(502, {"error": f"Toksnip could not compress the request: {exc}"})
            headers = {k: v for k, v in self.headers.items() if k.lower() not in SKIP_REQUEST}
            headers["Accept-Encoding"] = "identity"
            request = urllib.request.Request(UPSTREAMS[provider].rstrip("/") + upstream_path, data=body,
                                             headers=headers, method=self.command)
            try:
                upstream = urllib.request.urlopen(request, timeout=600)
            except urllib.error.HTTPError as exc:
                upstream = exc  # provider errors pass through unchanged
            except (urllib.error.URLError, TimeoutError) as exc:
                return self._reply(502, {"error": f"Could not reach {provider}: {exc}"})
            with upstream:
                self._relay(upstream, model if kind else None)

        def _relay(self, upstream, model):
            self.send_response(upstream.status if hasattr(upstream, "status") else upstream.code)
            for key, value in upstream.headers.items():
                if key.lower() not in SKIP_RESPONSE:
                    self.send_header(key, value)
            status = upstream.status if hasattr(upstream, "status") else upstream.code
            if status in (204, 304) or self.command == "HEAD":
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            streaming = "text/event-stream" in (upstream.headers.get("Content-Type") or "")
            kept, pending = [], b""
            while True:
                chunk = upstream.read1(65536) if hasattr(upstream, "read1") else upstream.read(65536)
                if not chunk:
                    break
                self.wfile.write(b"%x\r\n%s\r\n" % (len(chunk), chunk))
                self.wfile.flush()
                if model is not None:
                    if streaming:
                        pending += chunk
                        *lines, pending = pending.split(b"\n")
                        kept.extend(l for l in lines if b"usage" in l)
                    elif sum(len(c) for c in kept) < MAX_BODY:
                        kept.append(chunk)
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
            if model is None:
                return
            try:
                usage = _usage_from_stream(kept) if streaming else json.loads(b"".join(kept)).get("usage")
                squeeze.record_usage(model, usage)
            except Exception:  # bookkeeping never affects the reply
                pass

    return Handler


def build_compressor(args):
    if args.hosted:
        toksnip = Toksnip()
    else:
        try:
            toksnip = LocalToksnip()
        except ToksnipError:
            if not os.getenv("TOKSNIP_API_KEY"):
                raise SystemExit("toksnip-proxy: install the `toksnip` package to compress locally, "
                                 "or set TOKSNIP_API_KEY to use the hosted API.")
            toksnip = Toksnip()
    options = {k: v for k, v in {"method": args.method, "level": args.level}.items() if v}
    return Compressor(toksnip, min_chars=args.min_chars, roles=tuple(args.roles.split(",")),
                      cache_aware=not args.no_cache_aware, audit_log=args.audit_log, **options)


def serve(squeeze, host="127.0.0.1", port=8787, quiet=False):
    server = ThreadingHTTPServer((host, port), make_handler(squeeze, quiet))
    server.daemon_threads = True
    return server


def cli(argv=None):
    parser = argparse.ArgumentParser(prog="toksnip-proxy", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="127.0.0.1",
                        help="address to listen on (default 127.0.0.1: only this machine can use it)")
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--hosted", action="store_true", help="use the hosted API (needs TOKSNIP_API_KEY)")
    parser.add_argument("--method", default="auto")
    parser.add_argument("--level", default=None, help="light, medium or aggressive")
    parser.add_argument("--min-chars", type=int, default=500, help="leave shorter text alone (default 500)")
    parser.add_argument("--roles", default="user", help="comma-separated roles to compress (default user)")
    parser.add_argument("--no-cache-aware", action="store_true",
                        help="also compress earlier turns (system prompts are never touched)")
    parser.add_argument("--audit-log", default=None, metavar="FILE",
                        help="append one JSON line per compressed text: what was removed, and hashes")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)
    squeeze = build_compressor(args)
    server = serve(squeeze, args.host, args.port, args.quiet)
    where = f"http://{args.host}:{server.server_port}"
    print(f"toksnip-proxy on {where}\n  OPENAI_BASE_URL={where}/openai/v1\n  ANTHROPIC_BASE_URL={where}/anthropic\n"
          f"  stats: {where}/toksnip/stats", file=sys.stderr)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        print(json.dumps(squeeze.stats.as_dict(), indent=2), file=sys.stderr)


if __name__ == "__main__":
    cli()
