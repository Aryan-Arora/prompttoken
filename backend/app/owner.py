"""The owner page: how many people saved how many tokens, across everything Toksnip can count.

Only accounts listed in TOKSNIP_OWNER_USER_IDS (comma-separated account ids) can read it. Ids and not
email addresses, because anyone can sign up with an address they do not own while sign-up does not
verify it. Without the variable nobody can.
"""
import os
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException

from .auth import get_current_user
from .saved_runs import connection


def is_owner(user_id: str | None) -> bool:
    allowed = {part.strip() for part in os.getenv("TOKSNIP_OWNER_USER_IDS", "").split(",") if part.strip()}
    return bool(user_id) and user_id in allowed


def require_owner(user: dict = Depends(get_current_user)) -> dict:
    if not is_owner(user.get("sub")):
        raise HTTPException(status_code=404, detail="Not Found")  # the answer any missing page gives
    return user


# Each query returns one row per day (or per app) or one row of totals. `since` is the first UTC day.
_COUNTED = """
SELECT count(DISTINCT user_id) AS people,
       count(DISTINCT user_id) FILTER (WHERE source = 'web') AS web_people,
       count(DISTINCT user_id) FILTER (WHERE source = 'api') AS api_people,
       count(*) FILTER (WHERE source = 'web') AS web_runs,
       count(*) FILTER (WHERE source = 'api') AS api_runs,
       coalesce(sum(tokens_before - tokens_after) FILTER (WHERE source = 'web'), 0)::bigint AS web_saved,
       coalesce(sum(tokens_before - tokens_after) FILTER (WHERE source = 'api'), 0)::bigint AS api_saved
FROM usage_events WHERE created_at >= %(since)s::timestamp AT TIME ZONE 'UTC'
"""
_COUNTED_DAILY = """
SELECT (created_at AT TIME ZONE 'UTC')::date AS day,
       coalesce(sum(tokens_before - tokens_after) FILTER (WHERE source = 'web'), 0)::bigint AS web,
       coalesce(sum(tokens_before - tokens_after) FILTER (WHERE source = 'api'), 0)::bigint AS api
FROM usage_events WHERE created_at >= %(since)s::timestamp AT TIME ZONE 'UTC' GROUP BY 1
"""
_SHARED = """
SELECT count(DISTINCT id_hash) AS computers, count(DISTINCT user_id) AS people,
       coalesce(sum(runs), 0)::bigint AS runs, coalesce(sum(tokens_saved), 0)::bigint AS saved
FROM shared_savings JOIN shared_computers USING (id_hash) WHERE day >= %(since)s
"""
_SHARED_APPS = """
SELECT app, count(DISTINCT id_hash) AS computers, sum(runs)::bigint AS runs, sum(tokens_saved)::bigint AS tokens_saved
FROM shared_savings WHERE day >= %(since)s GROUP BY app ORDER BY 4 DESC, app
"""
_SHARED_TOP = """
SELECT coalesce(max(saved), 0)::bigint AS largest FROM (
    SELECT sum(tokens_saved) AS saved FROM shared_savings WHERE day >= %(since)s GROUP BY id_hash) each_computer
"""
_SHARED_DAILY = "SELECT day, sum(tokens_saved)::bigint AS shared FROM shared_savings WHERE day >= %(since)s GROUP BY day"
# The browser reports each compression on the Compress page (events.py) unless Do Not Track is on. Events
# from before `signed_in` existed count as signed out: there were no accounts then.
_SIGNED_OUT = """
SELECT day, sum(count)::bigint AS signed_out_runs FROM product_events
WHERE name = 'compress' AND coalesce(props->>'signed_in', 'no') = 'no' AND day >= %(since)s GROUP BY day
"""


def _totals(cur, since) -> dict:
    one = lambda sql: cur.execute(sql, {"since": since}).fetchone()
    counted, shared, top = one(_COUNTED), one(_SHARED), one(_SHARED_TOP)
    signed_out = sum(r["signed_out_runs"] for r in cur.execute(_SIGNED_OUT, {"since": since}).fetchall())
    return {
        "counted": {
            "people": counted["people"], "runs": counted["web_runs"] + counted["api_runs"],
            "tokens_saved": counted["web_saved"] + counted["api_saved"],
            **{name: {"people": counted[f"{name}_people"], "runs": counted[f"{name}_runs"],
                      "tokens_saved": counted[f"{name}_saved"]} for name in ("web", "api")}},
        "shared": {"computers": shared["computers"], "accounts": shared["people"], "runs": shared["runs"],
                   "tokens_saved": shared["saved"], "largest_computer": top["largest"],
                   "by_app": cur.execute(_SHARED_APPS, {"since": since}).fetchall()},
        "signed_out_runs": int(signed_out),
    }


def summary(days: int = 30, now: datetime | None = None) -> dict:
    today = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).date()
    since = today - timedelta(days=days - 1)
    fields = ("web", "api", "shared", "signed_out_runs")
    daily = {since + timedelta(days=i): dict.fromkeys(fields, 0) for i in range(days)}
    with connection() as conn, conn.cursor() as cur:
        result = {"days": days, "today": today.isoformat(),
                  "period": _totals(cur, since), "all_time": _totals(cur, "2000-01-01")}
        for sql in (_COUNTED_DAILY, _SHARED_DAILY, _SIGNED_OUT):
            for row in cur.execute(sql, {"since": since}).fetchall():
                day = row.pop("day")
                if day in daily:  # a computer whose clock is ahead can report tomorrow
                    daily[day].update({k: int(v) for k, v in row.items()})
    return {**result, "daily": [{"day": d.isoformat(), **v} for d, v in daily.items()]}
