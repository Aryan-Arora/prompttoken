"""Token counts per request, for the savings dashboard and the free monthly allowance.

Only counts are stored (tokens before and after, method, route), never prompt text.
"""

import os

from fastapi import HTTPException

from .saved_runs import connection

COUNTER = "gpt-4o"  # usage is measured with the o200k_base tokenizer
DEFAULT_FREE_MONTHLY_TOKENS = 2_000_000


def free_monthly_tokens() -> int:
    try:
        return max(0, int(os.getenv("TOKSNIP_FREE_MONTHLY_TOKENS", DEFAULT_FREE_MONTHLY_TOKENS)))
    except ValueError:
        return DEFAULT_FREE_MONTHLY_TOKENS


def record(user_id: str, source: str, result: dict, method: str, api_key_id=None) -> None:
    counts = result["tokens"].get(COUNTER) or next(iter(result["tokens"].values()), None)
    if counts is None:
        return
    route = (result.get("auto") or {}).get("route")
    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO usage_events (user_id, api_key_id, source, method, route, tokens_before, tokens_after)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (user_id, api_key_id, source, method, route, counts["before"], counts["after"]),
        )


def month_tokens(user_id: str) -> int:
    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT coalesce(sum(tokens_before), 0) AS n FROM usage_events
            WHERE user_id = %s AND source = 'api' AND created_at >= date_trunc('month', now())
            """,
            (user_id,),
        )
        return int(cur.fetchone()["n"])


def monthly_allowance(user_id: str) -> int:
    from . import billing

    return billing.monthly_tokens(user_id)


def check_allowance(user_id: str) -> None:
    allowance = monthly_allowance(user_id)
    if allowance and month_tokens(user_id) >= allowance:
        raise HTTPException(
            status_code=429,
            detail=f"This month's API allowance ({allowance:,} input tokens) is used up. It resets on the 1st; "
                   "a paid plan raises it.",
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
        "api_allowance": {"monthly_tokens": monthly_allowance(user_id), "used_this_month": month_tokens(user_id)},
    }


def delete_all(user_id: str) -> None:
    with connection() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM usage_events WHERE user_id = %s", (user_id,))
