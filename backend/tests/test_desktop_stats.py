"""The Mac app counts its own runs and reads them back. Runs in a subprocess, like
test_desktop_server.py, because desktop/server.py changes the shared app."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

PROBE = r"""
import json, sys
from pathlib import Path
from fastapi.testclient import TestClient
import server
from app import local_stats

root = Path(sys.argv[1])
key, base = "k" * 20, "http://127.0.0.1:8766"
app = server.create_app(root / "web", root / "data", 8766, key)
c = TestClient(app, base_url=base, headers={"cookie": f"{server.SESSION_COOKIE}={key}"})
TEXT = "Please could you kindly tidy this sentence in order to make it short."
body = {"text": TEXT, "method": "rules", "tokenizers": ["gpt-4o"]}
out = {"empty": c.get("/local/stats").json(), "file_after_read": (root / "data" / "stats.db").exists()}

out["window"] = c.post("/compress", json=body).json()
shortcut = c.post("/compress", json=body, headers={"x-toksnip-source": "shortcut"}).json()
out["before_choice"] = c.get("/local/today").json()
out["used"] = [c.post(f"/local/runs/{shortcut['run_id']}/used").status_code for _ in range(2)]
local_stats.record("mcp", "logs", "gpt-4o", 1000, 100, ["risky_items_removed"], client="claude-code")
out["stats"] = c.get("/local/stats?days=7").json()
out["bad_period"] = c.get("/local/stats?days=8").status_code
out["activity"] = c.get("/local/activity").json()
out["warned"] = c.get("/local/activity?warned=true").json()
out["secret_kept"] = b"kindly" in (root / "data" / "stats.db").read_bytes()
out["no_session"] = TestClient(app, base_url=base).get("/local/stats").status_code
out["foreign"] = c.request("DELETE", "/local/stats", headers={"origin": "https://evil.example"}).status_code

out["settings"] = c.put("/local/settings", json={"enabled": False}).json()
c.post("/compress", json=body)
out["runs_when_off"] = c.get("/local/today").json()["runs"]
out["on_again"] = c.put("/local/settings", json={"enabled": True, "menu_bar": False}).json()
local_stats.set_setting("share", "on")
local_stats.set_setting("share_id", "an-id")
out["clear"] = c.delete("/local/stats").status_code
out["cleared"] = c.get("/local/stats").json()
out["kept_settings"] = c.get("/local/settings").json()
out["kept_share_id"] = local_stats.get_setting("share_id")

import account, requests
KEY = "tks_" + "a" * 43
sent, reply = [], {}
class Reply:
    def __init__(self, status, body=None): self.status_code, self.body = status, body
    def json(self): return self.body
def fake(method, url, **options):
    sent.append([method, url, options["headers"].get("Authorization") == f"Bearer {KEY}", options["allow_redirects"]])
    if isinstance(reply["now"], Exception): raise reply["now"]
    return Reply(204) if method == "DELETE" else reply["now"]
requests.request = fake
row = {"day": out["stats"]["days"][-1]["day"], "source": "api", "key_name": "bot", "route": "logs",
       "runs": 2, "tokens_before": 500, "tokens_after": 100}
out["signed_out"] = c.get("/local/stats").json()["account"]
out["sent_signed_out"] = len(sent)
out["bad_key"] = c.put("/local/account", json={"key": "nope", "email": "a@example.com"}).status_code
out["connected"] = c.put("/local/account", json={"key": KEY, "email": "a@example.com"}).text
c.post("/compress", json=body)
reply["now"] = requests.ConnectionError()
out["offline"] = c.get("/local/stats?days=7").json()
reply["now"] = Reply(200, {"rows": [row]})
out["views"] = {v: c.get(f"/local/stats?days=7&view={v}&timezone=Asia/Kolkata").json() for v in ("all", "mac", "account")}
out["sent"] = list(sent)
out["disconnect"] = [c.delete("/local/account").json(), c.get("/local/account").json(), sent[-1][:2]]
c.put("/local/account", json={"key": KEY, "email": "a@example.com"})
reply["now"] = Reply(401)
out["revoked"] = c.get("/local/stats?days=7").json()["account"]
c.put("/local/account", json={"key": KEY, "email": "a@example.com"})
reply["now"] = requests.ConnectionError()
out["offline_sign_out"] = [c.delete("/local/account").json(), c.get("/local/account").json()["state"]]
plans = {"plans": [{"id": "free"}, {"id": "pro"}, {"id": "team"}], "currencies": {"usd": ["pro"], "inr": []}, "country": "IN"}
sent.clear()
reply["now"] = Reply(200, plans)
out["plan_signed_out"] = c.get("/local/plan").json()
c.put("/local/account", json={"key": KEY, "email": "a@example.com"})
reply["now"] = Reply(200, {**plans, "mine": {"plan": "pro"}})
out["plan_signed_in"] = c.get("/local/plan").json()
out["plan_sent"] = list(sent)
reply["now"] = Reply(404)
out["plan_old_server"] = c.get("/local/plan").status_code
reply["now"] = Reply(200, {"unexpected": True})
out["plan_odd_answer"] = c.get("/local/plan").status_code
requests.request = lambda *a, **o: Reply(401) if o["headers"] else Reply(200, plans)
out["plan_revoked"] = c.get("/local/plan").json()
requests.request = fake
(root / "data" / "stats.db").write_bytes(b"damaged" * 200)
out["damaged"] = c.get("/local/stats").status_code
out["compress_when_damaged"] = c.post("/compress", json=body).status_code
print(json.dumps(out))
"""


@pytest.fixture(scope="module")
def out(tmp_path_factory):
    root = tmp_path_factory.mktemp("stats")
    (root / "web").mkdir()
    (root / "web" / "index.html").write_text("<!doctype html>")
    bundled = REPO / "backend" / "app" / "vocab" / "tiktoken"
    if bundled.is_dir():  # lets this run offline after `python -m app.prefetch --bundle`
        shutil.copytree(bundled, root / "data" / "tiktoken-cache")
    env = {k: v for k, v in os.environ.items() if not k.startswith("TOKSNIP_STATS")}
    env["PYTHONPATH"] = os.pathsep.join([str(REPO / "backend"), str(REPO / "desktop")])
    done = subprocess.run([sys.executable, "-B", "-c", PROBE, str(root)], cwd=REPO / "backend", env=env,
                          capture_output=True, text=True, timeout=180)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


def test_nothing_is_written_before_the_first_run(out):
    assert out["empty"]["ever"] is False and len(out["empty"]["days"]) == 30
    assert out["file_after_read"] is False


def test_window_runs_count_and_shortcut_runs_wait_for_a_choice(out):
    counts = out["window"]["tokens"]["gpt-4o"]
    assert "run_id" not in out["window"]
    assert out["before_choice"]["runs"] == 1
    assert out["before_choice"]["saved"] == counts["before"] - counts["after"]
    assert out["used"] == [204, 404]  # a run counts once


def test_stats_join_every_program_on_this_mac(out):
    stats = out["stats"]
    assert stats["total"]["runs"] == 3 and stats["warned"] == 1
    assert len(stats["days"]) == 7 and stats["days"][-1]["runs"] == 3
    assert {(p["source"], p["client"]) for p in stats["places"]} == {
        ("app", None), ("shortcut", None), ("mcp", "claude-code")}
    assert {k["route"] for k in stats["kinds"]} == {"rules", "logs"}
    assert out["bad_period"] == 400


def test_activity_lists_runs_without_text(out):
    assert [r["source"] for r in out["activity"]["runs"]] == ["mcp", "shortcut", "app"]
    assert out["activity"]["more"] is False
    assert [r["source"] for r in out["warned"]["runs"]] == ["mcp"]
    assert out["secret_kept"] is False


def test_only_the_app_window_can_read_or_clear(out):
    assert out["no_session"] == out["foreign"] == 403


def test_switches_and_clear(out):
    assert out["settings"]["enabled"] is False
    assert out["runs_when_off"] == 3
    assert out["on_again"] == {"enabled": True, "locked": False, "menu_bar": False, "sharing": False}
    assert out["clear"] == 204 and out["cleared"]["ever"] is False
    assert out["kept_settings"]["menu_bar"] is False


def test_sharing_is_shown_and_survives_clear(out):
    assert out["settings"]["sharing"] is False  # off until `toksnip share on`
    assert out["kept_settings"]["sharing"] is True
    assert out["kept_share_id"] == "an-id"


def test_a_damaged_file_is_an_error_not_a_zero(out):
    assert out["damaged"] == 503
    assert out["compress_when_damaged"] == 200


def test_nothing_is_requested_before_sign_in(out):
    assert out["signed_out"] == {"state": "none", "email": "", "problem": ""}
    assert out["sent_signed_out"] == 0 and out["bad_key"] == 422
    assert "tks_" not in out["connected"]  # the key is never given back


def test_account_totals_join_the_macs(out):
    runs = {view: stats["total"]["runs"] for view, stats in out["views"].items()}
    assert runs == {"all": 3, "mac": 1, "account": 2}
    assert ("api", "bot") in {(p["source"], p["client"]) for p in out["views"]["all"]["places"]}
    # One request after the failed one: the second view uses the fresh copy. Only a read, and no redirects.
    assert out["sent"] == [["GET", "https://toksnip.com/api/v1/usage", True, False]] * 2


def test_offline_keeps_the_macs_own_counts(out):
    assert out["offline"]["total"]["runs"] == 1
    assert out["offline"]["account"]["state"] == "connected" and out["offline"]["account"]["problem"]


def test_plan_shows_what_is_on_sale_and_the_accounts_own(out):
    signed_out, signed_in, revoked = out["plan_signed_out"], out["plan_signed_in"], out["plan_revoked"]
    assert {p["id"]: p["on_sale"] for p in signed_out["plans"]} == {"free": False, "pro": True, "team": False}
    assert signed_out["mine"] is None and signed_out["country"] == "IN"
    assert signed_in["mine"] == {"plan": "pro"} and signed_in["account"]["state"] == "connected"
    # Only reads; the key goes nowhere else, and no request is made without need.
    assert out["plan_sent"] == [["GET", "https://toksnip.com/api/billing/plans", False, False],
                                ["GET", "https://toksnip.com/api/v1/plan", True, False]]
    assert revoked["account"]["state"] == "expired" and revoked["mine"] is None and len(revoked["plans"]) == 3


def test_a_plan_that_cannot_be_read_is_an_error(out):
    assert out["plan_old_server"] == out["plan_odd_answer"] == 502


def test_sign_out_ends_the_key(out):
    assert out["disconnect"] == [{"revoked": True}, {"state": "none", "email": ""},
                                 ["DELETE", "https://toksnip.com/api/v1/key"]]
    assert out["revoked"]["state"] == "expired"
    assert out["offline_sign_out"] == [{"revoked": False}, "none"]
