"""Team plan seats: the owner invites people with single-use links; members share the owner's allowance.

Only an account on the Team plan can invite. Members do not pay. If the owner's plan lapses, members
fall back to their own plan; their membership stays so the team works again when the owner renews.
"""
import hashlib
import secrets

from fastapi import HTTPException

from . import billing

INVITE_DAYS = 7


def _connection():
    from .saved_runs import connection

    return connection()


def _hash(code):
    return hashlib.sha256(code.encode()).hexdigest()


def _require_team_owner(cur, owner_id):
    cur.execute("SELECT * FROM subscriptions WHERE user_id = %s", (owner_id,))
    if billing.effective_plan(cur.fetchone()) != "team":
        raise HTTPException(status_code=403, detail="Inviting people needs the Team plan.")
    cur.execute("SELECT 1 FROM team_members WHERE member_id = %s", (owner_id,))
    if cur.fetchone():
        raise HTTPException(status_code=409, detail="Leave the team you are in before running your own.")


def _seats_used(cur, owner_id):
    cur.execute("SELECT count(*) AS n FROM team_members WHERE owner_id = %s", (owner_id,))
    return 1 + int(cur.fetchone()["n"])  # the owner holds a seat


def overview(user_id) -> dict:
    seats = billing.plans()["team"]["seats"]
    with _connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT owner_id FROM team_members WHERE member_id = %s", (user_id,))
        found = cur.fetchone()
        if found:
            cur.execute("SELECT * FROM subscriptions WHERE user_id = %s", (found["owner_id"],))
            active = billing.effective_plan(cur.fetchone()) == "team"
            return {"role": "member", "active": active, "seats": seats}
        cur.execute("SELECT * FROM subscriptions WHERE user_id = %s", (user_id,))
        if billing.effective_plan(cur.fetchone()) != "team":
            return {"role": "none", "seats": seats}
        cur.execute("SELECT member_id, email, joined_at FROM team_members WHERE owner_id = %s ORDER BY joined_at",
                    (user_id,))
        members = [{"id": r["member_id"], "email": r["email"], "joined_at": r["joined_at"].isoformat()}
                   for r in cur.fetchall()]
        cur.execute("SELECT count(*) AS n FROM team_invites WHERE owner_id = %s AND used_by IS NULL "
                    "AND expires_at > now()", (user_id,))
        pending = int(cur.fetchone()["n"])
    return {"role": "owner", "active": True, "seats": seats, "seats_used": 1 + len(members),
            "members": members, "pending_invites": pending}


def create_invite(owner_id) -> dict:
    code = secrets.token_urlsafe(18)
    with _connection() as conn, conn.cursor() as cur:
        _require_team_owner(cur, owner_id)
        cur.execute("SELECT count(*) AS n FROM team_invites WHERE owner_id = %s AND used_by IS NULL "
                    "AND expires_at > now()", (owner_id,))
        pending = int(cur.fetchone()["n"])
        if _seats_used(cur, owner_id) + pending >= billing.plans()["team"]["seats"]:
            raise HTTPException(status_code=409, detail="All seats are taken or invited. Remove someone first.")
        cur.execute("INSERT INTO team_invites (code_hash, owner_id, expires_at) "
                    "VALUES (%s, %s, now() + make_interval(days => %s)) RETURNING expires_at",
                    (_hash(code), owner_id, INVITE_DAYS))
        expires = cur.fetchone()["expires_at"]
    return {"code": code, "url": f"{billing.site_url()}/account?join={code}", "expires_at": expires.isoformat()}


def join(user_id, email, code) -> dict:
    if not code or len(code) > 100:
        raise HTTPException(status_code=404, detail="This invite link is not valid.")
    with _connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM team_invites WHERE code_hash = %s FOR UPDATE", (_hash(code),))
        invite = cur.fetchone()
        if not invite or invite["used_by"] or invite["expires_at"] is None:
            raise HTTPException(status_code=404, detail="This invite link is not valid or was already used.")
        cur.execute("SELECT now() > %s AS expired", (invite["expires_at"],))
        if cur.fetchone()["expired"]:
            raise HTTPException(status_code=410, detail="This invite link has expired. Ask for a new one.")
        owner = invite["owner_id"]
        if owner == user_id:
            raise HTTPException(status_code=400, detail="This is your own team's invite link.")
        cur.execute("SELECT 1 FROM team_members WHERE member_id = %s", (user_id,))
        if cur.fetchone():
            raise HTTPException(status_code=409, detail="You are already in a team. Leave it first.")
        cur.execute("SELECT 1 FROM team_members WHERE owner_id = %s LIMIT 1", (user_id,))
        if cur.fetchone():
            raise HTTPException(status_code=409, detail="You run a team yourself, so you cannot join another.")
        if billing.has_paid_plan(user_id):
            raise HTTPException(status_code=409, detail="Cancel your own paid plan before joining a team.")
        cur.execute("SELECT * FROM subscriptions WHERE user_id = %s", (owner,))
        if billing.effective_plan(cur.fetchone()) != "team":
            raise HTTPException(status_code=409, detail="This team's plan is not active.")
        if _seats_used(cur, owner) >= billing.plans()["team"]["seats"]:
            raise HTTPException(status_code=409, detail="This team has no free seats.")
        cur.execute("INSERT INTO team_members (member_id, owner_id, email) VALUES (%s, %s, %s)", (user_id, owner, email))
        cur.execute("UPDATE team_invites SET used_by = %s WHERE code_hash = %s", (user_id, _hash(code)))
    return overview(user_id)


def remove(owner_id, member_id) -> None:
    with _connection() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM team_members WHERE owner_id = %s AND member_id = %s RETURNING 1", (owner_id, member_id))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="Not on your team.")


def leave(member_id) -> None:
    with _connection() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM team_members WHERE member_id = %s RETURNING 1", (member_id,))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="You are not in a team.")


def delete_all(user_id) -> None:
    """Account deletion: leave any team, and dissolve the team this account runs."""
    with _connection() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM team_members WHERE member_id = %s OR owner_id = %s", (user_id, user_id))
        cur.execute("DELETE FROM team_invites WHERE owner_id = %s", (user_id,))
