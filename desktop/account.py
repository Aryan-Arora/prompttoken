"""The Toksnip account this Mac is connected to: its key (in memory only) and its online totals.

The key is an ordinary API key that the website made for this Mac. The Mac app keeps it in the
Keychain and hands it over at each start. Reading totals or the plan and ending the key are the only requests
made with it. This Mac's own counts are never sent with it.
"""
import threading
import time

import requests

API = "https://toksnip.com/api"
TIMEOUT = 10
FRESH_SECONDS = 60

_lock = threading.Lock()
_key: str | None = None
_email = ""
_expired = False
_cache: dict[tuple, tuple[float, list[dict]]] = {}


class AccountError(Exception):
    """A sentence for the screen."""


def connect(key: str, email: str) -> None:
    global _key, _email, _expired
    with _lock:
        _key, _email, _expired = key, email, False
        _cache.clear()


def state() -> dict:
    with _lock:
        return {"state": "expired" if _expired else "connected" if _key else "none", "email": _email}


def _request(method: str, path: str, key: str | None, **options) -> requests.Response:
    # Redirects are refused so the key cannot travel to another address.
    return requests.request(method, API + path, headers={"Authorization": f"Bearer {key}"} if key else {},
                            timeout=TIMEOUT, allow_redirects=False, **options)


def _refused(key: str) -> None:
    """The server no longer knows this key."""
    global _key, _expired
    with _lock:
        if _key == key:  # not replaced by a new sign-in meanwhile
            _key, _expired = None, True
            _cache.clear()


def usage(days: int, timezone: str) -> list[dict]:
    """The account's rows for the last `days` local days. Raises AccountError when they cannot be read."""
    with _lock:
        key, saved = _key, _cache.get((days, timezone))
    if key is None:
        return []
    if saved and time.monotonic() - saved[0] < FRESH_SECONDS:
        return saved[1]
    try:
        response = _request("GET", "/v1/usage", key, params={"days": days, "timezone": timezone})
        if response.status_code == 401:
            _refused(key)
            raise AccountError("This Mac was disconnected from your account. Sign in again in Settings.")
        if response.status_code != 200:
            raise AccountError("Your account's totals could not be loaded. This Mac's own counts are shown.")
        rows = [{"day": str(row["day"]), "source": str(row["source"]), "key_name": row["key_name"],
                 "route": str(row["route"]), "runs": int(row["runs"]), "tokens_before": int(row["tokens_before"]),
                 "tokens_after": int(row["tokens_after"])} for row in response.json()["rows"]]
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        raise AccountError("Your account could not be reached. This Mac's own counts are shown.") from exc
    with _lock:
        if _key == key:
            _cache[(days, timezone)] = (time.monotonic(), rows)
    return rows


def plan() -> dict:
    """The plans on sale and, when signed in, this account's own plan under "mine". Never kept, so a plan
    bought in the browser shows at the next look."""
    with _lock:
        key = _key
    try:
        response = _request("GET", "/v1/plan" if key else "/billing/plans", key)
        if key and response.status_code == 401:
            _refused(key)
            response = _request("GET", "/billing/plans", None)
        if response.status_code != 200:
            raise AccountError("The plans could not be loaded. Try again in a minute.")
        body = response.json()
        on_sale = {plan for plans in body["currencies"].values() for plan in plans}
        return {"plans": [{**plan, "on_sale": plan["id"] in on_sale} for plan in body["plans"]],
                "country": body.get("country"), "mine": body.get("mine")}
    except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise AccountError("Toksnip could not be reached. Check your connection to see your plan.") from exc


def disconnect() -> bool:
    """Forget the key. Returns False if the server could not be told, so the key still works there."""
    global _key, _email, _expired
    with _lock:
        key = _key
        _key, _email, _expired = None, "", False
        _cache.clear()
    if key is None:
        return True
    try:
        return _request("DELETE", "/v1/key", key).status_code in (204, 401)
    except requests.RequestException:
        return False
