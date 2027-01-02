"""The weekly "you saved $X" email, for accounts that switch it on.

Sent through Resend (https://resend.com) when these are set; nothing is sent otherwise:
  RESEND_API_KEY        the API key
  TOKSNIP_EMAIL_FROM    a sender on a domain verified in Resend, e.g. "Toksnip <hello@example.com>"
  CRON_SECRET           Vercel sends it as a bearer token when it runs the cron job (vercel.json)

The job runs every Monday. An account gets at most one email in six days, and none for a week
with no compressions. Every email has a one-click unsubscribe link (RFC 8058), and contains only
counts: no prompt text.
"""
import hmac
import html
import json
import os
import urllib.error
import urllib.request

from fastapi import HTTPException

from . import account_settings, usage
from .billing import site_url

BATCH = 200  # accounts per run, well inside a function's time limit


def configured() -> bool:
    return bool(os.getenv("RESEND_API_KEY") and os.getenv("TOKSNIP_EMAIL_FROM"))


def check_cron(authorization: str | None) -> None:
    secret = os.getenv("CRON_SECRET", "")
    if len(secret) < 16:
        raise HTTPException(status_code=503, detail="Scheduled jobs are not configured.")
    if not authorization or not hmac.compare_digest(authorization.encode(), f"Bearer {secret}".encode()):
        raise HTTPException(status_code=401, detail="Not allowed.")


def money(dollars: float) -> str:
    if dollars >= 100:
        return f"${dollars:,.0f}"
    if dollars >= 0.01:
        return f"${dollars:,.2f}"
    return "less than a cent"


def compose(summary: dict, settings: dict, unsubscribe_url: str) -> dict:
    """Subject, plain text and HTML for one account's week."""
    saved = summary["tokens_saved"]
    dollars = saved * settings["price_per_million"] / 1_000_000
    pct = round(100 * saved / summary["tokens_before"]) if summary["tokens_before"] else 0
    model = settings["price_model"] or "your price"
    price = f"${settings['price_per_million']:g} per million input tokens ({model})"
    subject = (f"You saved {money(dollars)} with Toksnip this week" if dollars >= 0.01
               else f"You saved {saved:,} tokens with Toksnip this week")
    lines = [
        f"This week Toksnip removed {saved:,} input tokens ({pct}% shorter) across "
        f"{summary['requests']:,} compressions.",
        f"At {price}, that is about {money(dollars)}.",
        "",
        f"See every day on your dashboard: {site_url()}/account",
        "",
        "Only token counts are kept, never your prompts. Prices are estimates; set your own on the dashboard.",
        f"Stop these emails: {unsubscribe_url}",
    ]
    text = "\n".join(lines)
    esc = html.escape
    body = (
        '<div style="font-family:system-ui,sans-serif;max-width:520px;line-height:1.5;color:#111">'
        f'<h1 style="font-size:22px">{esc(subject)}</h1>'
        f"<p>Toksnip removed <b>{saved:,}</b> input tokens ({pct}% shorter) across "
        f"{summary['requests']:,} compressions.</p>"
        f"<p>At {esc(price)}, that is about <b>{esc(money(dollars))}</b>.</p>"
        f'<p><a href="{esc(site_url())}/account">See every day on your dashboard</a></p>'
        '<p style="color:#666;font-size:13px">Only token counts are kept, never your prompts. Prices are '
        f'estimates; set your own on the dashboard. <a href="{esc(unsubscribe_url)}">Stop these emails</a>.</p>'
        "</div>"
    )
    return {"subject": subject, "text": text, "html": body, "dollars": round(dollars, 4)}


def send(to: str, message: dict, unsubscribe_url: str) -> None:
    payload = {
        "from": os.environ["TOKSNIP_EMAIL_FROM"], "to": [to], "subject": message["subject"],
        "text": message["text"], "html": message["html"],
        "headers": {"List-Unsubscribe": f"<{unsubscribe_url}>",
                    "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"},
    }
    request = urllib.request.Request(
        "https://api.resend.com/emails", data=json.dumps(payload).encode(), method="POST",
        headers={"Authorization": f"Bearer {os.environ['RESEND_API_KEY']}", "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=20) as response:
        response.read()


def _due():
    with account_settings._connection() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT * FROM account_settings WHERE weekly_email AND email IS NOT NULL "
            "AND (last_weekly_sent_at IS NULL OR last_weekly_sent_at < now() - interval '6 days') "
            "ORDER BY last_weekly_sent_at NULLS FIRST LIMIT %s", (BATCH,))
        return list(cur.fetchall())


def _mark_sent(user_id):
    with account_settings._connection() as conn, conn.cursor() as cur:
        cur.execute("UPDATE account_settings SET last_weekly_sent_at = now() WHERE user_id = %s", (user_id,))


def run(send_fn=None) -> dict:
    """Send this week's emails. Returns counts (no addresses) for the job log."""
    if not configured() and send_fn is None:
        return {"sent": 0, "skipped": 0, "failed": 0, "configured": False}
    send_fn = send_fn or send
    sent = skipped = failed = 0
    for row in _due():
        summary = usage.summary(row["user_id"], 7)
        if summary["requests"] == 0 or summary["tokens_saved"] <= 0:
            skipped += 1
            _mark_sent(row["user_id"])  # checked this week; look again next week
            continue
        link = f"{site_url()}/api/email/unsubscribe?token={row['unsubscribe_token']}"
        message = compose(summary, account_settings.public(row), link)
        try:
            send_fn(row["email"], message, link)
        except (urllib.error.URLError, TimeoutError, OSError, KeyError):
            failed += 1  # not marked: tried again on the next run
            continue
        _mark_sent(row["user_id"])
        sent += 1
    return {"sent": sent, "skipped": skipped, "failed": failed, "configured": True}
