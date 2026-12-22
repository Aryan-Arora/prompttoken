"""The "Send feedback" box: short messages people choose to send, read by the owner.

Stored: the message, a kind (bug, idea, praise, other), the page it was sent from, an optional
contact address the person typed, and their account id if they were signed in. Not stored: IP
address, cookies, device ids or any prompt text the person did not paste into the box themselves.
"""
from .events import PAGES

KINDS = {"bug", "idea", "praise", "other"}
MAX_MESSAGE = 2000
MAX_CONTACT = 200


def clean(kind: str, page: str, message: str, contact: str | None) -> dict:
    message = (message or "").strip()
    if not message:
        raise ValueError("Write a message first.")
    if len(message) > MAX_MESSAGE:
        raise ValueError(f"Keep it under {MAX_MESSAGE:,} characters.")
    contact = (contact or "").strip() or None
    if contact and len(contact) > MAX_CONTACT:
        raise ValueError("That contact is too long.")
    return {"kind": kind if kind in KINDS else "other", "page": page if page in PAGES else "other",
            "message": message, "contact": contact}


def record(item: dict, user_id: str | None = None) -> None:
    from .saved_runs import connection

    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO feedback (kind, page, message, contact, user_id) VALUES (%s, %s, %s, %s, %s)",
            (item["kind"], item["page"], item["message"], item["contact"], user_id),
        )


def recent(limit: int = 100) -> list[dict]:
    from .saved_runs import connection

    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, created_at, kind, page, message, contact, user_id IS NOT NULL AS signed_in "
            "FROM feedback ORDER BY created_at DESC LIMIT %s",
            (limit,),
        )
        return cur.fetchall()
