"""Opt-in sharing on the person's computer: consent, exactly what is sent, and never getting in the way."""
import json
import os
import sqlite3
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app import cli, local_stats, mcp_server, share

DAY = 86400


@pytest.fixture
def server(monkeypatch):
    """A stand-in for the website that keeps every request and answers with `server.status`."""
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.server.seen.append((self.path, body, dict(self.headers)))
            self.send_response(self.server.status)
            self.end_headers()

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    httpd.seen, httpd.status = [], 204
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    monkeypatch.setenv("TOKSNIP_SHARE_URL", f"http://127.0.0.1:{httpd.server_port}")
    yield httpd
    httpd.shutdown()


def run_at(when, client="claude-code", before=1000, after=400, source="mcp"):
    local_stats.record(source, "logs", "gpt-4o", before, after, ("secret_warning",), client)
    with sqlite3.connect(local_stats.path()) as conn:
        conn.execute("UPDATE runs SET at = ? WHERE id = (SELECT max(id) FROM runs)", (int(when),))


def wait_for_sender():
    for _ in range(200):
        if not share._sending.locked():
            return
        time.sleep(0.02)
    raise AssertionError("the sender is still running")


def answer(monkeypatch, *replies):
    replies = list(replies)
    monkeypatch.setattr(sys, "stdin", type("Terminal", (), {"isatty": lambda self: True})())
    asked = []
    monkeypatch.setattr("builtins.input", lambda text: asked.append(text) or replies.pop(0))
    return asked


def test_nothing_is_sent_until_the_person_says_yes(server):
    run_at(time.time())
    for _ in range(2):
        share.send_in_background()
        wait_for_sender()
        share.turn_off()  # and nothing after a no
    assert server.seen == [] and not share.enabled()


def test_the_whole_message(server):
    share.turn_on()
    share.send_in_background()  # a server start with nothing to send must not use up the hour
    wait_for_sender()
    now = int(time.time())
    run_at(now, "claude-code")
    run_at(now, "codex-mcp-client", 500, 100)
    run_at(now, "acme-internal-agent", 90, 100)
    run_at(now, None, 70, 20, source="shortcut")
    share.send_in_background()
    wait_for_sender()
    (path, body, headers), = server.seen
    day = time.strftime("%Y-%m-%d", time.gmtime(now))
    assert path == "/shared-savings" and set(body) == {"id", "days"}
    assert body["days"] == [
        {"day": day, "app": "claude-code", "runs": 1, "tokens_saved": 600},
        {"day": day, "app": "codex", "runs": 1, "tokens_saved": 400},
        {"day": day, "app": "mac-app", "runs": 1, "tokens_saved": 50},
        {"day": day, "app": "other", "runs": 1, "tokens_saved": -10}]
    assert headers["User-Agent"] == "toksnip"
    assert "acme" not in json.dumps([body, headers])


def test_only_runs_after_the_yes_and_days_not_yet_sent_in_full():
    share.turn_on()
    now = 1_800_000_000 - 1_800_000_000 % DAY + DAY // 2  # noon UTC
    local_stats.set_setting("share_since", str(now - 3 * DAY))
    run_at(now - 3 * DAY - 60)  # a minute before the yes
    run_at(now - 3 * DAY + 60)
    run_at(now - DAY - 3600)
    run_at(now - DAY + 3600)
    run_at(now)
    assert [d["runs"] for d in share.payload(now)["days"]] == [1, 2, 1]
    local_stats.set_setting("share_sent", str(now - DAY))  # yesterday at noon: that day goes again, whole
    assert [d["runs"] for d in share.payload(now)["days"]] == [2, 1]
    assert len(share.payload(now + 300 * DAY)["days"]) == 0  # too old for the server


def test_at_most_once_an_hour_and_a_failure_is_silent_and_retried(server, capsys):
    share.turn_on()
    run_at(time.time())
    server.status = 503
    for _ in range(3):
        share.send_in_background()
        wait_for_sender()
    assert len(server.seen) == 1 and local_stats.get_setting("share_sent") == ""
    server.status = 204
    local_stats.set_setting("share_tried", str(int(time.time()) - 3601))
    share.send_in_background()
    wait_for_sender()
    assert len(server.seen) == 2 and local_stats.get_setting("share_sent") != ""
    assert capsys.readouterr() == ("", "")


def test_a_server_that_never_answers_does_not_slow_a_read(tmp_path, monkeypatch):
    import socket

    with socket.socket() as silent:
        silent.bind(("127.0.0.1", 0))
        silent.listen()
        monkeypatch.setenv("TOKSNIP_SHARE_URL", f"http://127.0.0.1:{silent.getsockname()[1]}")
        monkeypatch.setattr(share, "TIMEOUT_SECONDS", 1.5)
        monkeypatch.setenv("TOKSNIP_ALLOWED_DIRS", str(tmp_path))
        (tmp_path / "a.log").write_text("INFO ok\n" * 200)
        mcp_server.read_file_compressed("a.log")  # load the tokenizer first
        share.turn_on()
        started = time.monotonic()
        assert "tokens" in mcp_server.read_file_compressed("a.log")
        assert time.monotonic() - started < 1 and share._sending.locked()
        wait_for_sender()


@pytest.mark.parametrize("name, value", [("DO_NOT_TRACK", "1"), ("TOKSNIP_SHARE", "off")])
def test_an_environment_variable_wins_over_an_earlier_yes(server, monkeypatch, name, value, capsys):
    share.turn_on()
    run_at(time.time())
    monkeypatch.setenv(name, value)
    share.send_in_background()
    wait_for_sender()
    assert server.seen == [] and cli.main(["share", "on"]) == 1
    cli.main(["share"])
    assert f"Sharing is off, because {name} is set" in capsys.readouterr().out


def test_setup_asks_once_and_no_is_the_default(monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", open(os.devnull))
    cli.ask_to_share()  # nobody at the keyboard
    assert not share.answered() and not local_stats.path().exists()
    asked = answer(monkeypatch, "")
    cli.ask_to_share()
    cli.ask_to_share()
    assert len(asked) == 1 and "[y/N]" in asked[0] and "Never your prompts" in asked[0]
    assert share.answered() and not share.enabled()


def test_setup_yes(monkeypatch):
    answer(monkeypatch, "y")
    cli.ask_to_share()
    assert share.enabled()


def test_share_shows_what_is_sent_and_week_says_so(capsys):
    cli.main(["week"])
    assert "Nothing is sent anywhere." in capsys.readouterr().out
    assert cli.main(["share"]) == 0
    out = capsys.readouterr().out
    assert "Sharing is off." in out and not local_stats.path().exists()
    assert cli.main(["share", "on"]) == 0
    run_at(time.time())
    capsys.readouterr()
    cli.main(["share"])
    out = capsys.readouterr().out
    assert json.dumps(share.payload(), indent=2) in out and out.isascii()
    cli.main(["week"])
    assert "Sharing is on" in capsys.readouterr().out
    assert cli.main(["share", "off"]) == 0 and not share.enabled()


def test_delete_removes_it_on_the_server_and_forgets_the_id(server, capsys):
    cli.main(["share", "on"])
    known = local_stats.get_setting("share_id")
    server.status = 503
    assert cli.main(["share", "delete"]) == 1
    assert not share.enabled() and local_stats.get_setting("share_id") == known  # off, and can be tried again
    server.status = 204
    assert cli.main(["share", "delete"]) == 0
    assert server.seen[-1][:2] == ("/shared-savings/delete", {"id": known})
    assert local_stats.get_setting("share_id") == ""


def test_connect_needs_a_yes_and_explains_a_bad_code(server, monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", open(os.devnull))
    assert cli.main(["share", "connect", "abc123abc123"]) == 1 and server.seen == []
    answer(monkeypatch, "y")
    assert cli.main(["share", "connect", "abc123abc123"]) == 0
    assert server.seen[0][:2] == ("/shared-savings/connect",
                                  {"id": local_stats.get_setting("share_id"), "code": "abc123abc123"})
    server.status = 404
    capsys.readouterr()
    assert cli.main(["share", "connect", "abc123abc123"]) == 1
    assert "already used" in capsys.readouterr().err


def test_an_unreachable_server_is_explained(capsys):
    cli.main(["share", "on"])
    assert cli.main(["share", "connect", "abc123abc123"]) == 1
    assert "Could not reach" in capsys.readouterr().err
