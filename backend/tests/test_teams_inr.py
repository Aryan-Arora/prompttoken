"""Team plan seats and the rupee (Razorpay) checkout."""
import hashlib
import hmac
import json
import os
import time
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import billing
from app.auth import get_current_user
from app.limits import reset_rate_limits
from app.main import app

MIGRATIONS = sorted((Path(__file__).parents[1] / "migrations").glob("*.sql"))
ORIGIN = {"Origin": "http://localhost:5173"}
RZP_SECRET = "rzp_webhook_secret"


def rzp_sig(body):
    return hmac.new(RZP_SECRET.encode(), body, hashlib.sha256).hexdigest()


def rzp_event(name, status, sub_id="sub_1", plan_id="plan_team_inr", user_id=None, current_end=None, created=None):
    return {"entity": "event", "event": name, "created_at": int(created or time.time()),
            "payload": {"subscription": {"entity": {
                "id": sub_id, "plan_id": plan_id, "status": status, "customer_id": "cust_1",
                "current_end": int(current_end or time.time() + 30 * 86400),
                "notes": {"user_id": user_id} if user_id else {}}}}}


def post_rzp(client, event, event_id=None):
    body = json.dumps(event).encode()
    headers = {"x-razorpay-signature": rzp_sig(body)}
    if event_id:
        headers["x-razorpay-event-id"] = event_id
    return client.post("/billing/webhook/razorpay", content=body, headers=headers)


# --- No database needed ---------------------------------------------------------------------------

def test_currencies_offer_only_plans_with_a_price(monkeypatch):
    for k in ("STRIPE_SECRET_KEY", "LEMONSQUEEZY_API_KEY", "STRIPE_PRICE_TEAM", "RAZORPAY_PLAN_TEAM"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_test_x")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "s")
    monkeypatch.setenv("RAZORPAY_PLAN_PRO", "plan_pro_inr")
    assert billing.public_plans()["currencies"] == {"usd": [], "inr": ["pro"]}
    monkeypatch.setenv("RAZORPAY_PLAN_TEAM", "plan_team_inr")
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk")
    monkeypatch.setenv("STRIPE_PRICE_PRO", "price_pro")
    monkeypatch.setenv("STRIPE_PRICE_TEAM", "price_team")
    plans = billing.public_plans()
    assert plans["currencies"] == {"usd": ["pro", "team"], "inr": ["pro", "team"]} and plans["billing_enabled"]
    assert billing.plan_for_price("stripe", "price_team") == "team"
    assert billing.plan_for_price("razorpay", "plan_pro_inr") == "pro"
    assert billing.plan_for_price("razorpay", "unknown") == "free"
    team = next(p for p in plans["plans"] if p["id"] == "team")
    assert team["seats"] == 5 and team["price_label_inr"].startswith("₹")


def test_razorpay_signature():
    body = b'{"event":"x"}'
    assert billing.verify_razorpay(body, rzp_sig(body), RZP_SECRET) == {"event": "x"}
    with pytest.raises(billing.BadSignature):
        billing.verify_razorpay(body, rzp_sig(b"other"), RZP_SECRET)


# --- With Postgres --------------------------------------------------------------------------------

needs_db = pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="needs TEST_DATABASE_URL")


@pytest.fixture
def db(monkeypatch):
    url = os.environ["TEST_DATABASE_URL"]
    with psycopg.connect(url, autocommit=True) as conn:
        for path in MIGRATIONS:
            sql = path.read_text()
            if conn.info.server_version >= 130000:
                sql = sql.replace("CREATE EXTENSION IF NOT EXISTS pgcrypto;", "")
            conn.execute(sql, prepare=False)
        for table in ("team_members", "team_invites", "subscriptions", "billing_events"):
            conn.execute(f"DELETE FROM {table}")
        conn.execute("DELETE FROM usage_events WHERE user_id LIKE 'tm-%'")
    monkeypatch.setenv("DATABASE_URL", url)
    for k in ("STRIPE_SECRET_KEY", "LEMONSQUEEZY_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_test_x")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "secret")
    monkeypatch.setenv("RAZORPAY_WEBHOOK_SECRET", RZP_SECRET)
    monkeypatch.setenv("RAZORPAY_PLAN_PRO", "plan_pro_inr")
    monkeypatch.setenv("RAZORPAY_PLAN_TEAM", "plan_team_inr")
    monkeypatch.setenv("TOKSNIP_TEAM_SEATS", "3")
    monkeypatch.setenv("TOKSNIP_TEAM_MONTHLY_TOKENS", "1000")
    monkeypatch.setenv("TOKSNIP_FREE_MONTHLY_TOKENS", "100")
    reset_rate_limits()
    yield url
    app.dependency_overrides.clear()


def as_user(user_id, email=None):
    app.dependency_overrides[get_current_user] = lambda: {"sub": user_id, "email": email}


def use_api(url, user_id, tokens):
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute("INSERT INTO usage_events (user_id, source, method, tokens_before, tokens_after) "
                     "VALUES (%s, 'api', 'auto', %s, 0)", (user_id, tokens))


@needs_db
def test_rupee_checkout_webhooks_and_cancel(db, monkeypatch):
    calls = []

    def fake_razorpay(path, payload=None, method="POST"):
        calls.append((path, payload, method))
        if path == "subscriptions":
            return {"id": "sub_1", "short_url": "https://rzp.io/i/abc", "status": "created"}
        return {"id": "sub_1", "status": "active", "short_url": "https://rzp.io/i/abc"}

    monkeypatch.setattr(billing, "_razorpay", fake_razorpay)
    client = TestClient(app)
    as_user("tm-owner", "owner@example.com")
    assert client.post("/account/billing/checkout", json={"plan": "team", "currency": "inr"},
                       headers=ORIGIN).json() == {"url": "https://rzp.io/i/abc"}
    assert calls[0][1]["plan_id"] == "plan_team_inr" and calls[0][1]["notes"]["user_id"] == "tm-owner"
    assert client.get("/account/billing").json()["plan"] == "free"  # not paid yet

    assert post_rzp(client, rzp_event("subscription.authenticated", "authenticated"), "ev1").json()["applied"] == "incomplete"
    assert post_rzp(client, rzp_event("subscription.activated", "active"), "ev2").json()["applied"] == "active"
    assert post_rzp(client, rzp_event("subscription.activated", "active"), "ev2").json()["applied"] == "duplicate"
    state = client.get("/account/billing").json()
    assert state["plan"] == "team" and state["can_cancel_here"] and state["monthly_tokens"] == 1000

    bad = json.dumps(rzp_event("subscription.cancelled", "cancelled")).encode()
    assert client.post("/billing/webhook/razorpay", content=bad,
                       headers={"x-razorpay-signature": "nope"}).status_code == 400

    assert client.post("/account/billing/cancel", headers=ORIGIN).json()["status"] == "canceling"
    assert calls[-1] == ("subscriptions/sub_1/cancel", {"cancel_at_cycle_end": 1}, "POST")
    # a later charge event for the same period does not undo the cancellation
    assert post_rzp(client, rzp_event("subscription.charged", "active", created=time.time() + 5), "ev3").json()[
        "applied"] == "canceling"
    assert client.get("/account/billing").json()["plan"] == "team"  # paid until the period ends
    assert post_rzp(client, rzp_event("subscription.cancelled", "cancelled", created=time.time() + 10), "ev4").json()[
        "applied"] == "canceled"
    assert client.get("/account/billing").json()["plan"] == "free"


@needs_db
def test_team_invites_seats_shared_allowance_and_leaving(db, monkeypatch):
    monkeypatch.setattr(billing, "_razorpay", lambda *a, **k: {"id": "sub_9", "short_url": "u"})
    client = TestClient(app)
    as_user("tm-solo")
    assert client.post("/account/team/invites", headers=ORIGIN).status_code == 403  # free plan

    as_user("tm-owner", "owner@example.com")
    client.post("/account/billing/checkout", json={"plan": "team", "currency": "inr"}, headers=ORIGIN)
    post_rzp(client, rzp_event("subscription.activated", "active", sub_id="sub_9", user_id="tm-owner"), "e1")
    first = client.post("/account/team/invites", headers=ORIGIN).json()
    second = client.post("/account/team/invites", headers=ORIGIN).json()
    assert first["url"].endswith(first["code"]) and "/account?join=" in first["url"]
    assert client.post("/account/team/invites", headers=ORIGIN).status_code == 409  # 3 seats: owner + 2 invites

    as_user("tm-a", "a@example.com")
    joined = client.post("/account/team/join", json={"code": first["code"]}, headers=ORIGIN).json()
    assert joined["role"] == "member" and joined["active"]
    assert client.post("/account/team/join", json={"code": first["code"]}, headers=ORIGIN).status_code == 404  # single use
    as_user("tm-b", "b@example.com")
    assert client.post("/account/team/join", json={"code": first["code"]}, headers=ORIGIN).status_code == 404  # used
    client.post("/account/team/join", json={"code": second["code"]}, headers=ORIGIN)

    as_user("tm-owner")
    team = client.get("/account/team").json()
    assert team["role"] == "owner" and team["seats_used"] == 3
    assert [m["email"] for m in team["members"]] == ["a@example.com", "b@example.com"]

    # the allowance (1000 tokens here) is shared by the whole team
    use_api(db, "tm-owner", 400)
    use_api(db, "tm-a", 700)
    as_user("tm-b")
    usage = client.get("/account/usage").json()["api_allowance"]
    assert usage == {"monthly_tokens": 1000, "used_this_month": 1100, "shared": True}
    from app import usage as usage_module
    with pytest.raises(Exception) as err:
        usage_module.check_allowance("tm-b")
    assert "team's API allowance" in str(err.value.detail)

    as_user("tm-owner")
    assert client.delete("/account/team/members/tm-b", headers=ORIGIN).status_code == 204
    as_user("tm-b")
    assert client.get("/account/team").json()["role"] == "none"
    assert client.get("/account/usage").json()["api_allowance"]["shared"] is False
    as_user("tm-a")
    assert client.post("/account/team/leave", headers=ORIGIN).status_code == 204
    assert client.get("/account/billing").json()["plan"] == "free"


@needs_db
def test_expired_invite_and_owner_deletion(db, monkeypatch):
    monkeypatch.setattr(billing, "_razorpay", lambda *a, **k: {"id": "sub_7", "short_url": "u"})
    client = TestClient(app)
    as_user("tm-owner2", "o@example.com")
    client.post("/account/billing/checkout", json={"plan": "team", "currency": "inr"}, headers=ORIGIN)
    post_rzp(client, rzp_event("subscription.activated", "active", sub_id="sub_7", user_id="tm-owner2"), "x1")
    code = client.post("/account/team/invites", headers=ORIGIN).json()["code"]
    with psycopg.connect(db, autocommit=True) as conn:
        conn.execute("UPDATE team_invites SET expires_at = now() - interval '1 minute'")
    as_user("tm-c")
    assert client.post("/account/team/join", json={"code": code}, headers=ORIGIN).status_code == 410
