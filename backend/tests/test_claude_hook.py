"""The hook that shortens long files Claude Code opens: what the model gets, and what is left alone."""
import io
import json
import sys
from types import SimpleNamespace

import pytest

from app import claude_hook, cli, local_stats

COMMAND = ["/opt/uv/uvx", "--from", "toksnip", "toksnip-mcp"]
LOG = "\n".join([f"2026-12-08 10:{i // 60:02d}:{i % 60:02d} INFO served path=/api/items status=200 duration_ms={30 + i % 40}"
                 for i in range(400)] + ["2026-12-08 10:59:59 ERROR payment failed: refused by db-42.internal"])
DOCUMENT = " ".join(f"Section {i} describes the policy of department {i} in plain words." for i in range(200)) \
    + " The warehouse in Leeds is managed by Priya Nandakumar."


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    monkeypatch.setattr(cli, "server_command", lambda: COMMAND)
    monkeypatch.setattr(cli, "check_own_command", lambda command: None)
    return tmp_path / "claude" / "settings.json"


def read(path, message="look at this", capsys=None, monkeypatch=None, event="PostToolUse", **extra):
    transcript = path.parent / "session.jsonl"
    transcript.write_text("\n".join(json.dumps(row) for row in (
        {"type": "user", "message": {"role": "user", "content": message}},
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Read"}]}},
        {"type": "user", "message": {"content": [{"type": "tool_result", "content": "who is it?"}]}})))
    sent = {"hook_event_name": event, "tool_name": "Read", "transcript_path": str(transcript),
            "tool_input": {"file_path": str(path), **extra.pop("asked", {})}, **extra}
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(buffer=io.BytesIO(json.dumps(sent).encode()), isatty=lambda: False))
    assert cli.main(["hook"]) == 0
    out = capsys.readouterr().out
    return json.loads(out) if out else None


@pytest.fixture
def opened(tmp_path, capsys, monkeypatch):
    def run(name, text, message="look at this", **extra):
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
        return read(path, message, capsys, monkeypatch, **extra)
    return run


def test_a_long_log_is_replaced_and_keeps_the_error(opened):
    reply = opened("app.log", LOG)
    file = reply["hookSpecificOutput"]["updatedToolOutput"]["file"]
    assert "db-42.internal" in file["content"] and len(file["content"]) < 0.3 * len(LOG)
    assert "offset and limit" in file["content"].split("\n")[0]  # how to get the original
    assert "app.log from" in reply["systemMessage"]
    (row,) = local_stats.recent()
    assert row["client"] == "claude-code" and row["tokens_after"] < row["tokens_before"]


def test_a_document_is_cut_around_the_question_in_the_last_message(opened):
    reply = opened("handbook.md", DOCUMENT, "Who manages the warehouse in Leeds?")
    text = reply["hookSpecificOutput"]["updatedToolOutput"]["file"]["content"]
    assert "Priya Nandakumar" in text and len(text) < 0.8 * len(DOCUMENT)


def test_an_earlier_question_is_never_used_for_the_current_message(opened, monkeypatch):
    monkeypatch.setattr(claude_hook, "TRANSCRIPT_WAIT", 0)
    assert opened("handbook.md", DOCUMENT, "Who manages the warehouse in Leeds?", prompt_id="a newer one") is None


@pytest.mark.parametrize("message", ["Fix the typos in handbook.md", "Can you summarise what handbook.md says?",
                                     "What are the main risks?", "look at handbook.md", "Who? " * 100])
def test_a_document_without_one_narrow_question_is_left_whole(opened, message):
    assert opened("handbook.md", DOCUMENT, message) is None


@pytest.mark.parametrize("name, text, extra", [
    ("short.log", LOG[:2000], {}),
    ("CLAUDE.md", DOCUMENT, {}),
    ("requirements.txt", DOCUMENT, {}),
    (".claude/notes.md", DOCUMENT, {}),
    ("app.log", LOG, {"asked": {"offset": 1, "limit": 50}}),
    ("app.log", LOG, {"asked": {"allow_large": True}}),
    ("app.log", LOG, {"tool_name": "Write"}),
])
def test_left_alone(opened, name, text, extra):
    assert opened(name, text, "Who manages the warehouse in Leeds?", **extra) is None


def test_a_file_claude_code_refuses_for_its_size_points_at_the_tool(opened):
    big = "File content (434.2KB) exceeds maximum allowed size (256KB)."
    reply = opened("app.log", LOG, event="PostToolUseFailure", error=big)
    assert "read_file_compressed" in reply["hookSpecificOutput"]["additionalContext"]
    assert opened("app.log", LOG, event="PostToolUseFailure", error="File does not exist.") is None


@pytest.mark.parametrize("sent", [b"", b"[]", b"{}", b'{"tool_name": "Read", "hook_event_name": "PostToolUse"}',
                                  b'{"tool_name": "Read", "tool_input": {"file_path": "/no/such.log"}}'])
def test_a_failure_says_nothing_so_the_full_file_goes_through(sent, capsys, monkeypatch):
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(buffer=io.BytesIO(sent)))
    assert claude_hook.run() == 0
    assert capsys.readouterr().out == ""


def test_on_and_off_leave_the_rest_of_the_settings_alone(settings, capsys):
    mine = {"model": "opus", "hooks": {"PostToolUse": [{"matcher": "Read", "hooks": [{"type": "command", "command": "mine"}]}],
                                       "Stop": []}}
    settings.parent.mkdir()
    settings.write_text(json.dumps(mine))
    for _ in range(2):  # a second time changes nothing
        assert cli.main(["auto", "on"]) == 0
    config = json.loads(settings.read_text())
    assert config["model"] == "opus" and config["hooks"]["PostToolUse"][0] == mine["hooks"]["PostToolUse"][0]
    handlers = config["hooks"]["PostToolUse"][1]["hooks"]
    assert len(config["hooks"]["PostToolUse"]) == 2 and len(handlers) == len(claude_hook.FILES)
    assert [handlers[0]["command"], *handlers[0]["args"]] == ["/opt/uv/uvx", "--from", "toksnip~=0.4", "toksnip", "hook"]
    capsys.readouterr()
    assert cli.main(["auto"]) == 0 and "is on" in capsys.readouterr().out
    assert cli.main(["auto", "off"]) == 0
    assert json.loads(settings.read_text()) == mine


@pytest.mark.parametrize("content", ["{ // mine\n}", "[]", '{"hooks": []}', '{"hooks": {"PostToolUse": {}}}'])
def test_settings_we_cannot_edit_safely_are_not_touched(settings, content, capsys):
    settings.parent.mkdir()
    settings.write_text(content)
    assert cli.main(["auto", "on"]) == 1
    assert settings.read_text() == content and "not changed" in capsys.readouterr().err
