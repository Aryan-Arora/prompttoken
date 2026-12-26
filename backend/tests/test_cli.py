"""`toksnip setup` and `toksnip try`: what they change on disk and what a new user is told."""
import json
import os
import stat
import sys

import pytest

from app import cli, logs, mcp_server, services
from app.sample_log import SAMPLE_NAME, sample_log

COMMAND = ["/opt/uv/uvx", "--from", "toksnip", "toksnip-mcp"]


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(cli, "server_command", lambda: COMMAND)
    monkeypatch.setattr(cli, "check_server", lambda command, env: None)
    monkeypatch.setattr(cli, "find_claude", lambda: None)
    monkeypatch.setattr(cli, "find_codex", lambda: None)
    monkeypatch.setattr(sys, "stdin", open(os.devnull))
    return tmp_path


@pytest.fixture
def cursor(home):
    (home / ".cursor").mkdir()
    return home / ".cursor" / "mcp.json"


def test_cursor_setup_keeps_everything_else_in_the_file(cursor, home):
    cursor.write_text(json.dumps({"mcpServers": {"other": {"command": "x"}}, "note": "café"}))
    cursor.chmod(0o600)
    assert cli.main(["setup"]) == 0
    config = json.loads(cursor.read_text(encoding="utf-8"))
    assert config["mcpServers"]["other"] == {"command": "x"} and config["note"] == "café"
    entry = config["mcpServers"]["toksnip"]
    assert [entry["command"], *entry["args"]] == COMMAND
    assert entry["env"] == {"TOKSNIP_ALLOWED_DIRS": str(home)}  # commands stay off unless asked for
    assert [p.name for p in cursor.parent.iterdir()] == ["mcp.json"]
    if os.name == "posix":
        assert stat.S_IMODE(cursor.stat().st_mode) == 0o600


@pytest.mark.parametrize("content", ['{"mcpServers": {} // my servers\n}', "[]", '{"mcpServers": []}'])
def test_a_cursor_file_we_cannot_edit_safely_is_not_touched(cursor, content, capsys):
    cursor.write_text(content)
    assert cli.main(["setup"]) == 1
    assert cursor.read_text() == content
    assert '"toksnip": {' in capsys.readouterr().out  # the entry to add by hand


def test_running_setup_twice_leaves_an_existing_entry(cursor, capsys):
    cursor.write_text('{"mcpServers": {"toksnip": {"command": "mine"}}}')
    assert cli.main(["setup", "--commands"]) == 0
    assert json.loads(cursor.read_text())["mcpServers"]["toksnip"] == {"command": "mine"}
    assert "already had a toksnip entry" in capsys.readouterr().out


@pytest.mark.skipif(os.name != "posix", reason="uses a shell script as a stand-in for claude")
@pytest.mark.parametrize("reply, code, expected", [
    ("Added", 0, "connected, in every project"),
    ("MCP server toksnip already exists in user config", 1, "already had a toksnip entry"),
    ("Something broke", 1, "not connected. Something broke"),
])
def test_claude_code_is_connected_for_every_project(home, monkeypatch, capsys, reply, code, expected):
    fake = home / "claude"
    fake.write_text(f'#!/bin/sh\necho "$@" > "{home}/args"\necho "{reply}"\nexit {code}\n')
    fake.chmod(0o755)
    monkeypatch.setattr(cli, "find_claude", lambda: str(fake))
    assert cli.main(["setup", "--commands"]) == (0 if "entry" in expected or code == 0 else 1)
    assert expected in capsys.readouterr().out
    assert (home / "args").read_text().split() == [
        "mcp", "add", "--scope", "user", "--env", "TOKSNIP_ENABLE_COMMANDS=1", "--transport", "stdio", "toksnip", "--", *COMMAND]
    # Long files are shortened without asking only once Claude Code is connected.
    assert (home / ".claude" / "settings.json").exists() == ("Something" not in reply)


@pytest.mark.skipif(os.name != "posix", reason="uses a shell script as a stand-in for codex")
@pytest.mark.parametrize("exists", [False, True])
def test_codex_is_connected_and_an_existing_entry_is_kept(home, monkeypatch, capsys, exists):
    fake = home / "codex"
    fake.write_text(f'#!/bin/sh\necho "$@" >> "{home}/args"\n[ "$2" = get ] && exit {0 if exists else 1}\nexit 0\n')
    fake.chmod(0o755)
    monkeypatch.setattr(cli, "find_codex", lambda: str(fake))
    assert cli.main(["setup", "--commands"]) == 0
    calls = (home / "args").read_text().splitlines()
    assert calls[0] == "mcp get toksnip"
    add = "mcp add toksnip --env TOKSNIP_ENABLE_COMMANDS=1 -- " + " ".join(COMMAND)
    assert calls[1:] == ([] if exists else [add])
    assert ("already had" if exists else "Codex: connected") in capsys.readouterr().out


def test_a_server_that_does_not_start_changes_nothing(cursor, monkeypatch, capsys):
    monkeypatch.undo()
    monkeypatch.setenv("HOME", str(cursor.parent.parent))
    monkeypatch.setenv("USERPROFILE", str(cursor.parent.parent))
    monkeypatch.setattr(sys, "stdin", open(os.devnull))
    monkeypatch.setattr(cli, "find_claude", lambda: None)
    monkeypatch.setattr(cli, "find_codex", lambda: None)
    monkeypatch.setattr(cli, "server_command", lambda: [sys.executable, "-c", "raise SystemExit(3)"])
    assert cli.main(["setup"]) == 1
    assert not cursor.exists() and "nothing was changed" in capsys.readouterr().err


def test_no_app_found_prints_the_entry(home, capsys):
    assert cli.main(["setup"]) == 1
    assert "mcpServers" in capsys.readouterr().out


def test_a_uv_cache_path_is_never_saved(monkeypatch, tmp_path):
    for folder in (tmp_path / "bin", tmp_path / "archive-v0" / "x" / "bin"):
        folder.mkdir(parents=True)
    suffix = ".exe" if os.name == "nt" else ""
    for name in ("bin/uvx", "bin/toksnip-mcp", "archive-v0/x/bin/toksnip-mcp"):
        (tmp_path / (name + suffix)).touch(mode=0o755)
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    cached = tmp_path / "archive-v0" / "x"
    monkeypatch.setattr(sys, "prefix", str(cached))
    monkeypatch.setattr(sys, "executable", str(cached / "bin" / "python"))
    assert cli.server_command()[1:] == ["--from", "toksnip", "toksnip-mcp"]
    monkeypatch.setattr(sys, "prefix", str(tmp_path))
    monkeypatch.setattr(sys, "executable", str(tmp_path / "bin" / "python"))
    assert len(cli.server_command()) == 1


def test_the_sample_saves_a_lot_and_keeps_both_halves_of_the_answer(tmp_path, monkeypatch):
    monkeypatch.setenv("TOKSNIP_ALLOWED_DIRS", str(tmp_path))
    reply = mcp_server.read_file_compressed(path=SAMPLE_NAME)
    summary, _, text = reply.partition("\n")
    assert "built-in sample" in summary
    assert "pool size changed from 50 to 5" in text and "pool 5/5 in use" in text
    assert not logs.missing_messages(sample_log(), text)
    counts = services.compress_prompt(sample_log(), tokenizer_ids=["gpt-4o"], method="logs")["tokens"]["gpt-4o"]
    assert counts["saved_pct"] >= 60


def test_a_real_file_with_the_sample_name_wins(tmp_path, monkeypatch):
    monkeypatch.setenv("TOKSNIP_ALLOWED_DIRS", str(tmp_path))
    (tmp_path / SAMPLE_NAME).write_text("my own notes\n")
    assert "my own notes" in mcp_server.read_file_compressed(path=SAMPLE_NAME)


def test_try_reports_the_saving_and_the_kept_errors(tmp_path, capsys):
    log = tmp_path / "app.log"
    log.write_text(sample_log())
    assert cli.main(["try", str(log)]) == 0
    out = capsys.readouterr().out
    assert "fewer" in out and "Different warnings and errors kept: 5 of 5" in out
    assert cli.main(["try", str(tmp_path / "missing.log")]) == 1
    assert "Could not read" in capsys.readouterr().err
