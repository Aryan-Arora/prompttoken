"""Stats, Activity and Settings for the Mac app, read from the counts kept on this Mac.

Only desktop/server.py adds these routes, behind its session check, and nothing here is on the website.
Nothing here sends this Mac's counts anywhere. When the person signs in, the app reads the account's
own website and API totals (see account.py). If the person switched on `toksnip share`, the MCP server
and the command send daily totals from the same file, the app's own runs included.
"""
import re
import secrets
import sqlite3
from collections import OrderedDict
from datetime import date, timedelta

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

import account
from app import local_stats, routes
from app.api_models import CompressRequest

COUNTER = "gpt-4o"
PERIODS = (7, 30, 90)
MAX_PENDING = 20
VIEWS = ("all", "mac", "account")


class SettingsChange(BaseModel):
    enabled: bool | None = None
    menu_bar: bool | None = None


class SignIn(BaseModel):
    key: str = Field(pattern=r"^tks_[A-Za-z0-9_-]{20,90}$", repr=False)
    email: str = Field(max_length=320)


def _readable(fn, *args, **kwargs):
    """A damaged or locked file must show an error, never a zero."""
    try:
        return fn(*args, **kwargs)
    except (sqlite3.Error, OSError) as exc:
        raise HTTPException(status_code=503, detail="The stats file on this Mac could not be opened.") from exc


def _total(rows: list[dict]) -> dict:
    return {key: sum(row[key] for row in rows) for key in ("runs", "tokens_before", "tokens_after")}


def _run_from(result: dict, req: CompressRequest) -> tuple | None:
    tokens = result.get("tokens") or {}
    tokenizer = COUNTER if COUNTER in tokens else next(iter(tokens), None)
    if tokenizer is None:
        return None
    counts = tokens[tokenizer]
    codes = [w.get("code") for w in result.get("warnings") or []]
    return ((result.get("auto") or {}).get("route") or req.method, tokenizer, counts["before"], counts["after"], codes)


def _settings() -> dict:
    return {
        "enabled": local_stats.enabled(),
        "locked": local_stats.off_by_environment(),
        "menu_bar": local_stats.get_setting("menu_bar", "1") != "0",
        "sharing": local_stats.get_setting("share") == "on",  # chosen with `toksnip share`, never here
    }


def build_router() -> APIRouter:
    router = APIRouter()
    pending: OrderedDict[str, tuple] = OrderedDict()

    @router.post("/compress")
    async def compress(req: CompressRequest, request: Request):
        """The shared endpoint, plus a count. A shortcut run is counted only once the person takes the
        shorter text, because the preview can also be cancelled."""
        result = await routes.compress(req, request.headers.get("authorization"))
        run = _run_from(result, req)
        if run is None:
            return result
        if request.headers.get("x-toksnip-source") == "shortcut":
            run_id = secrets.token_urlsafe(12)
            pending[run_id] = run
            while len(pending) > MAX_PENDING:
                pending.popitem(last=False)
            return {**result, "run_id": run_id}
        await run_in_threadpool(local_stats.record, "app", *run)
        return result

    @router.post("/local/runs/{run_id}/used", status_code=204)
    def used(run_id: str) -> None:
        run = pending.pop(run_id, None)
        if run is None:
            raise HTTPException(status_code=404, detail="Unknown run.")
        local_stats.record("shortcut", *run)

    @router.get("/local/today")
    def today():
        """What the menu bar shows."""
        total = _total(_readable(local_stats.daily, 1))
        return {**total, "saved": total["tokens_before"] - total["tokens_after"],
                "menu_bar": _readable(_settings)["menu_bar"]}

    @router.get("/local/stats")
    def stats(days: int = 30, view: str = "all", timezone: str = "UTC"):
        if days not in PERIODS or view not in VIEWS or not re.fullmatch(r"[A-Za-z0-9_+/-]{1,64}", timezone):
            raise HTTPException(status_code=400, detail="Unknown period, view or time zone.")
        mac = view != "account"
        rows = _readable(local_stats.daily, days) if mac else []
        kinds = _readable(local_stats.by_route, days) if mac else []
        online, problem = [], ""
        if view != "mac" and account.state()["state"] == "connected":
            try:
                online = [{**row, "client": row.get("key_name")} for row in account.usage(days, timezone)]
            except account.AccountError as exc:
                problem = str(exc)
        rows, kinds = rows + online, kinds + online
        first = date.today() - timedelta(days=days - 1)
        by_day = {(first + timedelta(days=n)).isoformat(): [] for n in range(days)}
        places: dict[tuple, list] = {}
        for row in rows:
            by_day.setdefault(row["day"], []).append(row)
            places.setdefault((row["source"], row["client"]), []).append(row)
        return {
            "days": [{"day": day, **_total(found)} for day, found in sorted(by_day.items())],
            "total": _total(rows),
            "kinds": [{key: row[key] for key in ("route", "runs", "tokens_before", "tokens_after")} for row in kinds],
            "places": [{"source": source, "client": client, **_total(found)}
                       for (source, client), found in places.items()],
            "warned": _readable(local_stats.warned, days) if mac else 0,
            # Tells "nothing yet" from "nothing in this period".
            "ever": bool(rows) or bool(_readable(local_stats.recent, 1)),
            "enabled": _readable(local_stats.enabled),
            "account": {**account.state(), "problem": problem},
        }

    @router.get("/local/account")
    def account_state():
        return account.state()

    @router.get("/local/plan")
    def plan():
        try:
            found = account.plan()
        except account.AccountError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        return {**found, "account": account.state()}

    @router.put("/local/account")
    def sign_in(body: SignIn):
        """The Mac app hands over the key it keeps in the Keychain. It stays in memory here."""
        account.connect(body.key, body.email)
        return account.state()

    @router.delete("/local/account")
    def sign_out():
        """Forgets the key, and ends it on the server when that can be reached."""
        return {"revoked": account.disconnect()}

    @router.get("/local/activity")
    def activity(warned: bool = False, before: int | None = None):
        rows = _readable(local_stats.recent, 51, before, warned)
        return {"runs": rows[:50], "more": len(rows) > 50}

    @router.get("/local/settings")
    def settings():
        return _readable(_settings)

    @router.put("/local/settings")
    def change(body: SettingsChange):
        for key, value in body.model_dump(exclude_none=True).items():
            _readable(local_stats.set_setting, key, "1" if value else "0")
        return _readable(_settings)

    @router.delete("/local/stats", status_code=204)
    def clear() -> None:
        _readable(local_stats.clear)

    return router
