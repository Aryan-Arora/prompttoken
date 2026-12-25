"""First-party product analytics: daily counters of which features are used.

Why our own: Vercel Web Analytics counts page views, but its custom events need a paid plan, and the
questions that matter ("do people use Auto? do they copy the result? which file types?") are events.

Privacy, by construction:
  * only allow-listed event names and properties are kept, and every value is coarse (a method name,
    a level, a percentage bucket); anything else is dropped before it reaches the database;
  * rows are daily totals (day, name, props, count); there is no user id, IP address, cookie or
    device id, so a count cannot be traced to a person;
  * the browser sends nothing when Do Not Track or Global Privacy Control is on.
"""
import os
from datetime import date

from fastapi import HTTPException

METHODS = {"auto", "rules", "logs", "lm", "query", "question_lm", "hybrid"}
LEVELS = {"light", "medium", "aggressive"}
ROUTES = {"logs", "question", "prose", "rules", "skip", "math", "lm", "query", "ranker"}
FILE_TYPES = {"txt", "log", "md", "csv", "json", "pdf", "docx", "other"}
PAGES = {"home", "analyze", "compress", "benchmarks", "docs", "account", "other"}
SAVED_BUCKETS = {"0", "1-9", "10-24", "25-49", "50-74", "75-100"}

# event name -> {property: allowed values (a set) or a validator}
EVENTS = {
    "compress": {"method": METHODS, "level": LEVELS, "route": ROUTES, "saved": SAVED_BUCKETS,
                 "warned": {"yes", "no"}, "signed_in": {"yes", "no"}},
    "compress_failed": {"method": METHODS, "status": {"400", "413", "429", "503", "504", "5xx", "network"}},
    "analyze": {"tokenizers": {"1", "2", "3", "4+"}, "offline_missing": {"yes", "no"}},
    "copy_result": {"page": PAGES},
    "upload_file": {"type": FILE_TYPES},
    "sample_used": {"page": PAGES},
    "save_run": {"kind": {"analysis", "compression"}},
    "sign_in_started": {},
    "api_key_created": {},
    "weekly_email_toggled": {"on": {"yes", "no"}},
    "docs_copy": {"what": {"mcp", "api", "sdk", "shortcut", "other"}},
}


def saved_bucket(pct) -> str:
    try:
        pct = float(pct)
    except (TypeError, ValueError):
        return "0"
    for limit, name in ((1, "0"), (10, "1-9"), (25, "10-24"), (50, "25-49"), (75, "50-74")):
        if pct < limit:
            return name
    return "75-100"


def clean(name, props) -> tuple[str, dict] | None:
    """The event reduced to allow-listed, coarse values, or None if the name is unknown."""
    allowed = EVENTS.get(name)
    if allowed is None:
        return None
    props = props if isinstance(props, dict) else {}
    kept = {}
    for key, values in allowed.items():
        value = props.get(key)
        if key == "saved" and value is not None and str(value) not in values:
            value = saved_bucket(value)
        if value is not None and str(value) in values:
            kept[key] = str(value)
    return name, kept


def enabled() -> bool:
    return bool(os.getenv("DATABASE_URL")) and os.getenv("TOKSNIP_EVENTS", "1") != "0"


def record(name: str, props: dict) -> None:
    from .saved_runs import connection

    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO product_events (day, name, props, count) VALUES (%s, %s, %s::jsonb, 1)
            ON CONFLICT (day, name, props) DO UPDATE SET count = product_events.count + 1
            """,
            (date.today(), name, _json(props)),
        )


def summary(days: int = 30) -> dict:
    from .saved_runs import connection

    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT name, props, sum(count)::int AS n FROM product_events
            WHERE day >= current_date - %s::int GROUP BY name, props ORDER BY name, n DESC
            """,
            (days,),
        )
        rows = cur.fetchall()
        cur.execute(
            """
            SELECT day, name, sum(count)::int AS n FROM product_events
            WHERE day >= current_date - %s::int GROUP BY day, name ORDER BY day
            """,
            (days,),
        )
        daily = cur.fetchall()
    totals = {}
    for row in rows:
        totals[row["name"]] = totals.get(row["name"], 0) + row["n"]
    return {
        "days": days,
        "totals": totals,
        "breakdown": [{"name": r["name"], "props": r["props"], "count": r["n"]} for r in rows],
        "daily": [{"day": r["day"].isoformat(), "name": r["name"], "count": r["n"]} for r in daily],
    }


def check_admin(authorization: str | None) -> None:
    """The summary is for the owner: a bearer token equal to TOKSNIP_ADMIN_TOKEN (at least 24 characters)."""
    import hmac

    expected = os.getenv("TOKSNIP_ADMIN_TOKEN", "")
    given = (authorization or "").removeprefix("Bearer ").removeprefix("bearer ")
    if len(expected) < 24 or not hmac.compare_digest(given.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Not allowed.")


def _json(props: dict) -> str:
    import json

    return json.dumps(props, sort_keys=True, separators=(",", ":"))
