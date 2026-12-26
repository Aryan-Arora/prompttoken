"""Opt-in sharing of token savings from this computer (`toksnip share`).

Off until the person says yes, in `toksnip setup` or with `toksnip share on`. When on, the MCP server
sends totals per UTC day and app: how many runs and how many tokens were saved, from the moment sharing
was switched on. `payload` builds the whole message, and `toksnip share` prints it. The random id in it
lets a day's total be updated instead of counted twice; it is made when sharing is switched on.

Sending happens in the background, at most once an hour, and every failure is ignored: the counts stay
in local_stats and go with a later try. Only the standard library is used.
"""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.request
import uuid

from . import local_stats

DEFAULT_URL = "https://toksnip.vercel.app/api"  # the address that never redirects; the SDK uses it too
EVERY_SECONDS = 3600
TIMEOUT_SECONDS = 5
MAX_DAYS = 31  # the server takes no older days
_sending = threading.Lock()


def url() -> str:
    return os.getenv("TOKSNIP_SHARE_URL", "").strip().rstrip("/") or DEFAULT_URL


def blocked_by() -> str | None:
    """The environment variable that keeps sharing off whatever the person chose earlier, if any."""
    if os.getenv("TOKSNIP_SHARE", "").strip().lower() in ("0", "off", "false", "no"):
        return "TOKSNIP_SHARE"
    if os.getenv("DO_NOT_TRACK", "").strip().lower() not in ("", "0", "false", "no"):
        return "DO_NOT_TRACK"
    return None


def answered() -> bool:
    """Whether the person already said yes or no, so setup does not ask again."""
    return bool(local_stats.get_setting("share"))


def enabled() -> bool:
    return not blocked_by() and local_stats.get_setting("share") == "on"


def turn_on() -> None:
    if local_stats.get_setting("share") == "on":
        return
    if not local_stats.get_setting("share_id"):
        local_stats.set_setting("share_id", str(uuid.uuid4()))
    local_stats.set_setting("share_since", str(int(time.time())))
    local_stats.set_setting("share_tried", "0")
    local_stats.set_setting("share", "on")


def turn_off() -> None:
    local_stats.set_setting("share", "off")


def app_name(source: str, client: str | None) -> str:
    """One of a few fixed names. A tool we do not know is "other": its own name is never sent."""
    if source != "mcp":
        return "mac-app"
    name = (client or "").lower()
    if name == "claude-code":
        return "claude-code"
    if name.startswith("codex"):
        return "codex"
    return "cursor" if name.startswith("cursor") else "other"


def payload(now: float | None = None) -> dict:
    """Everything a send contains: today's totals and those of any day not yet sent in full."""
    now = time.time() if now is None else now
    since = int(local_stats.get_setting("share_since") or now)
    first = max(since, int(now) - (MAX_DAYS - 1) * 86400)
    sent = int(local_stats.get_setting("share_sent") or 0)
    # A day is final once a send happened after it ended, so start at the day of the last send. That
    # day's total must cover all of it since sharing began, because it replaces the earlier number.
    first = max(first, sent - sent % 86400)
    totals: dict[tuple[str, str], list[int]] = {}
    for row in local_stats.utc_days(first):
        total = totals.setdefault((row["day"], app_name(row["source"], row["client"])), [0, 0])
        total[0] += row["runs"]
        total[1] += row["tokens_before"] - row["tokens_after"]
    return {"id": local_stats.get_setting("share_id"),
            "days": [{"day": day, "app": app, "runs": runs, "tokens_saved": saved}
                     for (day, app), (runs, saved) in sorted(totals.items())]}


def post(path: str, body: dict) -> None:
    """Raises OSError when the server cannot be reached or refuses (HTTPError is an OSError)."""
    # The plain name replaces urllib's own header, which would add the Python version.
    request = urllib.request.Request(url() + path, json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "User-Agent": "toksnip"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as reply:
        reply.read(1000)


def send() -> bool:
    """Send now if there is something to send. Raises OSError or sqlite3.Error."""
    now = int(time.time())
    message = payload(now)
    if not message["days"]:
        return False
    post("/shared-savings", message)
    local_stats.set_setting("share_sent", str(now))
    return True


def _send_if_due() -> None:
    try:
        if not enabled():
            return
        now = int(time.time())
        if 0 <= now - int(local_stats.get_setting("share_tried") or 0) < EVERY_SECONDS:
            return
        if not payload(now)["days"]:
            return  # nothing yet, so the first run can go as soon as it happens
        local_stats.set_setting("share_tried", str(now))  # first, so a failure also waits an hour
        send()
    except Exception:
        pass  # sharing must never disturb the tool; the counts are still here for the next try
    finally:
        _sending.release()


def send_in_background() -> None:
    """Called after each counted run and when the server starts. Returns at once and never raises."""
    if not _sending.acquire(blocking=False):
        return
    try:
        threading.Thread(target=_send_if_due, name="toksnip-share", daemon=True).start()
    except RuntimeError:  # the program is shutting down
        _sending.release()


def connect(code: str) -> None:
    """Link this computer to the account that made the one-time code on the website."""
    post("/shared-savings/connect", {"id": local_stats.get_setting("share_id"), "code": code})


def delete() -> None:
    """Remove what this computer shared from the server, then forget its id."""
    known = local_stats.get_setting("share_id")
    turn_off()
    if known:
        post("/shared-savings/delete", {"id": known})
        local_stats.set_setting("share_id", "")
        local_stats.set_setting("share_sent", "")
