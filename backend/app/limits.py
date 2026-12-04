"""Configurable beta request limits for prompt-processing endpoints."""

import hashlib
import os
import threading
import time
from collections import defaultdict, deque
from math import ceil

from starlette.responses import JSONResponse


DEFAULT_MAX_REQUEST_BYTES = 256_000
DEFAULT_RATE_REQUESTS = 60
DEFAULT_RATE_WINDOW_SECONDS = 60

_LIMITED_PREFIXES = (
    "/account",
    "/benchmark/results",
    "/benchmark/runs",
    "/compress",
    "/lint",
    "/tokenize",
)


def _positive_int(name: str, default: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        return default
    return value if value > 0 else default


class _RateWindows:
    def __init__(self):
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window_seconds: int) -> bool:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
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

        max_bytes = _positive_int("TOKSNIP_MAX_REQUEST_BYTES", DEFAULT_MAX_REQUEST_BYTES)
        rate_requests = _positive_int("TOKSNIP_RATE_LIMIT_REQUESTS", DEFAULT_RATE_REQUESTS)
        rate_window = _positive_int(
            "TOKSNIP_RATE_LIMIT_WINDOW_SECONDS", DEFAULT_RATE_WINDOW_SECONDS
        )

        if not _rate_windows.allow(_client_key(scope), rate_requests, rate_window):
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
    headers = {name.lower(): value for name, value in scope.get("headers", [])}
    authorization = headers.get(b"authorization")
    if authorization:
        return "auth:" + hashlib.sha256(authorization).hexdigest()

    forwarded = headers.get(b"x-forwarded-for", b"").decode("ascii", "ignore")
    address = forwarded.split(",", 1)[0].strip() if forwarded else ""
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
