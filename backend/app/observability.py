"""Privacy-safe structured logging for the public API."""

import json
import logging
import time
import uuid

from starlette.requests import Request


logger = logging.getLogger("toksnip.api")
API_VERSION = "1"


def _write_event(level: int, event: str, **fields) -> None:
    """Write one JSON event using only fields chosen by the caller."""
    payload = {"event": event, **fields}
    logger.log(level, json.dumps(payload, separators=(",", ":"), sort_keys=True))


async def request_observability(request: Request, call_next):
    """Add a request ID and log failures without reading sensitive request data."""
    request_id = uuid.uuid4().hex
    started = time.perf_counter()

    try:
        response = await call_next(request)
    except Exception as exc:
        _write_event(
            logging.ERROR,
            "http_exception",
            error_type=type(exc).__name__,
            method=request.method,
            request_id=request_id,
            route=_route_template(request),
        )
        raise

    response.headers["X-Request-ID"] = request_id
    response.headers["X-Toksnip-API-Version"] = API_VERSION
    if response.status_code >= 400:
        _write_event(
            logging.ERROR if response.status_code >= 500 else logging.WARNING,
            "http_error",
            duration_ms=round((time.perf_counter() - started) * 1000, 2),
            method=request.method,
            request_id=request_id,
            route=_route_template(request),
            status=response.status_code,
        )
    return response


def _route_template(request: Request) -> str:
    """Return the declared route, never a user-controlled raw URL or query string."""
    route = request.scope.get("route")
    return getattr(route, "path", "<unmatched>")
