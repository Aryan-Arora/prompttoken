"""Token counts per request, for the savings dashboard and the free monthly allowance.

Only counts are stored (tokens before and after, method, route), never prompt text.
"""

import hashlib
import os
import uuid
from datetime import date, datetime, time, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import psycopg
from fastapi import HTTPException

from ._version import engine_version
from .saved_runs import connection

COUNTER = "gpt-4o"  # usage is measured with the o200k_base tokenizer
DEFAULT_FREE_MONTHLY_TOKENS = 2_000_000


def free_monthly_tokens() -> int:
    try:
        return max(0, int(os.getenv("TOKSNIP_FREE_MONTHLY_TOKENS", DEFAULT_FREE_MONTHLY_TOKENS)))
    except ValueError:
        return DEFAULT_FREE_MONTHLY_TOKENS


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def receipt(original: str, result: dict, method: str) -> dict:
    """What this compression did, without the text: hashes of the text before and after, so the holder
    of either text can show it matches. Added to API replies and kept with the usage counts."""
    return {
        "id": str(uuid.uuid4()),
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "original_sha256": sha256(original),
        "compressed_sha256": sha256(result.get("compressed", original)),
        "method": method,
        "route": (result.get("auto") or {}).get("route"),
        "removed_spans": sum(1 for s in result.get("segments") or [] if s.get("kind") == "removed"),
        "warnings": [w.get("code") for w in result.get("warnings") or [] if isinstance(w, dict)],
        "engine_version": engine_version(),
    }


def record(user_id: str, source: str, result: dict, method: str, api_key_id=None, receipt: dict | None = None) -> None:
    counts = result["tokens"].get(COUNTER) or next(iter(result["tokens"].values()), None)
    if counts is None:
        return
    route = (result.get("auto") or {}).get("route")
    r = receipt or {}
    base = (user_id, api_key_id, source, method, route, counts["before"], counts["after"])
    with connection() as conn, conn.cursor() as cur:
        try:
            cur.execute(
                """
                INSERT INTO usage_events (user_id, api_key_id, source, method, route, tokens_before, tokens_after,
                                          receipt_id, original_sha256, compressed_sha256, removed_spans,
                                          warning_codes, engine_version)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (*base, r.get("id"), r.get("original_sha256"), r.get("compressed_sha256"), r.get("removed_spans"),
                 r.get("warnings"), r.get("engine_version")),
            )
        except psycopg.errors.UndefinedColumn:
            # Migration 007 not applied yet: keep counting usage without the receipt.
            conn.rollback()
            cur.execute(
                """
                INSERT INTO usage_events (user_id, api_key_id, source, method, route, tokens_before, tokens_after)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                base,
            )


def audit(user_id: str, limit: int = 100, before=None) -> list:
    """The account's newest receipts, newest first (counts and hashes; never text)."""
    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT receipt_id, created_at, source, method, route, tokens_before, tokens_after,
                   original_sha256, compressed_sha256, removed_spans, warning_codes, engine_version
            FROM usage_events
            WHERE user_id = %s AND receipt_id IS NOT NULL AND (%s::timestamptz IS NULL OR created_at < %s)
            ORDER BY created_at DESC LIMIT %s
            """,
            (user_id, before, before, limit),
        )
        rows = cur.fetchall()
    return [{**r, "receipt_id": str(r["receipt_id"]), "created_at": r["created_at"].isoformat(),
             "warning_codes": list(r["warning_codes"] or [])} for r in rows]


def month_tokens(user_ids) -> int:
    """API input tokens this month for one account, or for several (a team's shared allowance)."""
    ids = [user_ids] if isinstance(user_ids, str) else list(user_ids)
    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT coalesce(sum(tokens_before), 0) AS n FROM usage_events
            WHERE user_id = ANY(%s) AND source = 'api' AND created_at >= date_trunc('month', now())
            """,
            (ids,),
        )
        return int(cur.fetchone()["n"])


def allowance(user_id: str) -> dict:
    from . import billing

    monthly, pool = billing.allowance_scope(user_id)
    return {"monthly_tokens": monthly, "used_this_month": month_tokens(pool), "shared": len(pool) > 1}


def monthly_allowance(user_id: str) -> int:
    from . import billing

    return billing.monthly_tokens(user_id)


def check_allowance(user_id: str) -> None:
    state = allowance(user_id)
    if state["monthly_tokens"] and state["used_this_month"] >= state["monthly_tokens"]:
        whose = "Your team's" if state["shared"] else "This month's"
        raise HTTPException(
            status_code=429,
            detail=f"{whose} API allowance ({state['monthly_tokens']:,} input tokens) is used up. It resets on "
                   "the 1st; a bigger plan raises it.",
        )


def summary(user_id: str, days: int = 30) -> dict:
    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT count(*) AS requests,
                   coalesce(sum(tokens_before), 0) AS tokens_before,
                   coalesce(sum(tokens_after), 0) AS tokens_after
            FROM usage_events
            WHERE user_id = %s AND created_at >= now() - make_interval(days => %s)
            """,
            (user_id, days),
        )
        totals = cur.fetchone()
        cur.execute(
            """
            SELECT to_char(date_trunc('day', created_at), 'YYYY-MM-DD') AS day,
                   count(*) AS requests,
                   sum(tokens_before) AS tokens_before,
                   sum(tokens_after) AS tokens_after
            FROM usage_events
            WHERE user_id = %s AND created_at >= now() - make_interval(days => %s)
            GROUP BY 1 ORDER BY 1
            """,
            (user_id, days),
        )
        by_day = list(cur.fetchall())
        cur.execute(
            """
            SELECT source, count(*) AS requests,
                   sum(tokens_before) AS tokens_before, sum(tokens_after) AS tokens_after
            FROM usage_events
            WHERE user_id = %s AND created_at >= now() - make_interval(days => %s)
            GROUP BY source ORDER BY source
            """,
            (user_id, days),
        )
        by_source = list(cur.fetchall())
    to_int = lambda row: {k: int(v) if k != "day" and k != "source" else v for k, v in row.items()}
    totals = to_int(totals)
    return {
        "days": days,
        "counter": COUNTER,
        "requests": totals["requests"],
        "tokens_before": totals["tokens_before"],
        "tokens_after": totals["tokens_after"],
        "tokens_saved": totals["tokens_before"] - totals["tokens_after"],
        "by_day": [to_int(r) for r in by_day],
        "by_source": [to_int(r) for r in by_source],
        "api_allowance": allowance(user_id),
    }


def breakdown(user_id: str, days: int, tz: str) -> list[dict]:
    """Counts per day in `tz` (today included), source, API key name and kind of text."""
    try:
        zone = ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError, OSError) as exc:
        raise HTTPException(status_code=400, detail="Unknown time zone.") from exc
    first = datetime.now(zone).date() - timedelta(days=days - 1)
    starts = _midnights(first, days, zone)
    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT width_bucket(u.created_at, %s::timestamptz[]) AS bucket,
                   u.source, k.name AS key_name, coalesce(u.route, u.method) AS route,
                   count(*) AS runs, sum(u.tokens_before) AS tokens_before, sum(u.tokens_after) AS tokens_after
            FROM usage_events u LEFT JOIN api_keys k ON k.id = u.api_key_id
            WHERE u.user_id = %s AND u.created_at >= %s
            GROUP BY 1, 2, 3, 4 ORDER BY 1, 2, 3, 4
            """,
            (starts, user_id, starts[0]),
        )
        counts = ("runs", "tokens_before", "tokens_after")
        return [{"day": (first + timedelta(days=row.pop("bucket") - 1)).isoformat(), **row,
                 **{name: int(row[name]) for name in counts}} for row in cur.fetchall()]


def _midnights(first: date, count: int, zone: tzinfo) -> list[datetime]:
    """The start of each local day as an instant, so the database needs no time zone names of its own: some
    Postgres builds leave out older ones such as Asia/Calcutta, which Chrome still reports."""
    return [datetime.combine(first + timedelta(days=i), time(), zone) for i in range(count)]


def _totals(rows) -> dict:
    before, after = (sum(int(r[k]) for r in rows) for k in ("tokens_before", "tokens_after"))
    return {"requests": sum(int(r["requests"]) for r in rows), "tokens_before": before, "tokens_after": after,
            "tokens_saved": before - after}


def week(user_id: str, tz: str = "UTC", now: datetime | None = None) -> dict:
    """This calendar week (from Monday, in the reader's time zone) and all of last week.

    Like every count here it covers signed-in website runs and API key calls. Savings that someone chose
    to share from their own computer are self-reported and kept apart, in shared_savings.py.
    """
    try:
        zone = ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        tz, zone = "UTC", timezone.utc
    now = (now or datetime.now(timezone.utc)).astimezone(zone)
    today = now.date()
    monday = today - timedelta(days=today.weekday())
    first = monday - timedelta(days=7)
    starts = _midnights(first, (today - first).days + 1, zone)
    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT width_bucket(created_at, %s::timestamptz[]) AS bucket, source, count(*) AS requests,
                   sum(tokens_before) AS tokens_before, sum(tokens_after) AS tokens_after
            FROM usage_events
            WHERE user_id = %s AND created_at >= %s AND created_at <= %s
            GROUP BY 1, 2
            """,
            (starts, user_id, starts[0], now),
        )
        rows = [{**r, "day": first + timedelta(days=r["bucket"] - 1)} for r in cur.fetchall()]
    current = [r for r in rows if r["day"] >= monday]
    days = [monday + timedelta(days=i) for i in range(today.weekday() + 1)]
    return {
        "counter": COUNTER,
        "timezone": tz,
        "week_start": monday.isoformat(),
        "today": today.isoformat(),
        "this_week": _totals(current),
        "last_week": _totals([r for r in rows if r["day"] < monday]),
        "by_day": [{"day": d.isoformat(), **_totals([r for r in current if r["day"] == d])} for d in days],
        "by_source": [{"source": s, **_totals([r for r in current if r["source"] == s])} for s in ("web", "api")],
    }


def delete_all(user_id: str) -> None:
    with connection() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM usage_events WHERE user_id = %s", (user_id,))
