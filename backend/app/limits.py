"""Configurable beta request limits for prompt-processing endpoints."""

import os
import threading
import time
from collections import defaultdict, deque
from math import ceil

from starlette.responses import JSONResponse


# A 200,000-character prompt in a non-Latin script is about 600 KB in UTF-8, so analysis and
# compression requests may be about 1 MB. A saved item carries the original, the result and the
# comparison, so it may be larger; both stay under the 4.5 MB request cap of Vercel functions.
DEFAULT_MAX_REQUEST_BYTES = 1_000_000
DEFAULT_MAX_SAVE_BYTES = 3_500_000
DEFAULT_MAX_EVENT_BYTES = 2_000  # an analytics event is a name and a few short properties
DEFAULT_MAX_SHARE_BYTES = 20_000  # a month of daily totals for every app fits well inside
DEFAULT_RATE_REQUESTS = 60
SHARE_RATE_REQUESTS = 10  # each computer sends at most once an hour, and several can share an address
FEEDBACK_RATE_REQUESTS = 5  # a person writing messages, not a script
DEFAULT_RATE_WINDOW_SECONDS = 60

_LIMITED_PREFIXES = (
    "/account",
    "/benchmark/results",
    "/billing",
    "/benchmark/runs",
    "/compress",
    "/cron",
    "/email",
    "/events",
    "/feedback",
    "/lint",
    "/owner",
    "/shared-savings",
    "/tokenize",
    "/v1",
)


def _positive_int(name: str, default: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        return default
    return value if value > 0 else default


_MAX_TRACKED_CLIENTS = 10_000


class _RateWindows:
    def __init__(self):
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window_seconds: int) -> bool:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            if len(self._events) > _MAX_TRACKED_CLIENTS:
                for stale in [k for k, v in self._events.items() if not v or v[-1] <= cutoff]:
                    del self._events[stale]
            events = self._events[key]
            while events and events[0] <= cutoff:
                events.popleft()
            if len(events) >= limit:
                return False
            events.append(now)
            return True

    def clear(self) -> None:
        with self._lock:
            self._events.clear()


_rate_windows = _RateWindows()


def _max_bytes(scope) -> int:
    """The body limit for this request. TOKSNIP_MAX_REQUEST_BYTES, when set, applies to every route."""
    if os.getenv("TOKSNIP_MAX_REQUEST_BYTES"):
        return _positive_int("TOKSNIP_MAX_REQUEST_BYTES", DEFAULT_MAX_REQUEST_BYTES)
    path = scope.get("path", "")
    if scope.get("method") == "POST" and (path == "/account/runs" or path.startswith("/account/runs/")):
        return DEFAULT_MAX_SAVE_BYTES
    if path == "/events":
        return DEFAULT_MAX_EVENT_BYTES
    if path.startswith("/shared-savings"):
        return DEFAULT_MAX_SHARE_BYTES
    return DEFAULT_MAX_REQUEST_BYTES


def reset_rate_limits() -> None:
    """Clear in-process counters for tests and controlled local restarts."""
    _rate_windows.clear()


class RequestLimitsMiddleware:
    """Reject excessive bodies and bursts before FastAPI parses sensitive data."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not _is_limited(scope.get("path", "")):
            await self.app(scope, receive, send)
            return

        max_bytes = _max_bytes(scope)
        rate_requests = _positive_int("TOKSNIP_RATE_LIMIT_REQUESTS", DEFAULT_RATE_REQUESTS)
        rate_window = _positive_int(
            "TOKSNIP_RATE_LIMIT_WINDOW_SECONDS", DEFAULT_RATE_WINDOW_SECONDS
        )

        client = _client_key(scope)
        if scope.get("path", "").startswith("/shared-savings"):
            # Open to anyone and written to the database, so it gets its own, smaller allowance.
            client, rate_requests = "share:" + client, min(rate_requests, SHARE_RATE_REQUESTS)
        elif scope.get("path") == "/feedback" and scope.get("method") == "POST":
            client, rate_requests = "feedback:" + client, min(rate_requests, FEEDBACK_RATE_REQUESTS)
        if not _rate_windows.allow(client, rate_requests, rate_window):
            await JSONResponse(
                {"detail": "Too many requests. Try again later."},
                status_code=429,
                headers={"Retry-After": str(ceil(rate_window))},
            )(scope, receive, send)
            return

        content_length = _content_length(scope)
        if content_length is not None and content_length > max_bytes:
            await _too_large(max_bytes, scope, receive, send)
            return

        if scope.get("method") not in {"POST", "PUT", "PATCH"}:
            await self.app(scope, receive, send)
            return

        body = bytearray()
        more_body = True
        while more_body:
            message = await receive()
            if message["type"] != "http.request":
                await self.app(scope, _single_message(message), send)
                return
            body.extend(message.get("body", b""))
            if len(body) > max_bytes:
                await _too_large(max_bytes, scope, receive, send)
                return
            more_body = message.get("more_body", False)

        delivered = False

        async def replay_body():
            nonlocal delivered
            if delivered:
                return {"type": "http.disconnect"}
            delivered = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay_body, send)


def _is_limited(path: str) -> bool:
    return any(path == prefix or path.startswith(f"{prefix}/") for prefix in _LIMITED_PREFIXES)


def _content_length(scope) -> int | None:
    for name, value in scope.get("headers", []):
        if name.lower() == b"content-length":
            try:
                return int(value)
            except ValueError:
                return None
    return None


def _client_key(scope) -> str:
    """Identify the caller by network address only.

    The Authorization header is never part of the key: it is unverified here, so a made-up token
    per request would otherwise give every request its own fresh allowance. Behind Vercel the
    platform sets x-vercel-forwarded-for / x-forwarded-for itself; elsewhere, put a proxy in front
    that sets x-real-ip, or the address of the direct connection is used.
    """
    headers = {name.lower(): value for name, value in scope.get("headers", [])}
    address = ""
    for name in (b"x-vercel-forwarded-for", b"x-real-ip", b"x-forwarded-for"):
        value = headers.get(name, b"").decode("ascii", "ignore")
        address = value.split(",", 1)[0].strip()
        if address:
            break
    if not address:
        client = scope.get("client")
        address = client[0] if client else "unknown"
    return "client:" + address[:128]


def _single_message(message):
    delivered = False

    async def receive_once():
        nonlocal delivered
        if delivered:
            return {"type": "http.disconnect"}
        delivered = True
        return message

    return receive_once


async def _too_large(max_bytes, scope, receive, send):
    await JSONResponse(
        {"detail": f"Request body exceeds the {max_bytes}-byte limit."},
        status_code=413,
    )(scope, receive, send)
