"""Ctrl+G in Claude Code: the typed prompt next to a shorter one, and only the person's choice changes it."""
import json
import os
import shlex
import sys

import pytest

from app import cli, local_stats, prompt_review

LOG = "Why did the payment fail? Here is the log:\n\n" + "\n".join(
    [f"2026-12-08 10:{i // 60:02d}:{i % 60:02d} INFO served path=/api/items status=200 duration_ms={30 + i % 40}" for i in range(300)]
    + ["2026-12-08 10:59:59 ERROR payment failed: refused by db-42.internal"])


@pytest.fixture
def prompt(tmp_path, monkeypatch):
    for stream in (sys.stdin, sys.stdout):
        monkeypatch.setattr(stream, "isatty", lambda: True, raising=False)
    path = tmp_path / "claude-prompt-1234.md"
    path.write_text(LOG)
    return path


@pytest.mark.parametrize("choice", [prompt_review.REPLACE, prompt_review.KEEP, prompt_review.EDIT])
def test_only_the_choice_changes_the_prompt(prompt, monkeypatch, choice):
    seen, opened = {}, []
    monkeypatch.setattr(prompt_review, "choose", lambda long, short, *counts: seen.update(long=long, short=short) or choice)
    monkeypatch.setattr(prompt_review, "open_editor", lambda path: opened.append(path) or 0)
    assert cli.main(["edit", str(prompt)]) == 0
    assert seen["long"] == LOG and "db-42.internal" in seen["short"] and "Why did the payment fail?" in seen["short"]
    assert prompt.read_text() == (seen["short"] if choice == prompt_review.REPLACE else LOG)
    assert bool(opened) == (choice == prompt_review.EDIT)
    assert len(local_stats.recent()) == (choice == prompt_review.REPLACE)


def test_other_files_go_to_the_usual_editor(tmp_path, monkeypatch):
    # Git and other programs started by Claude Code inherit $VISUAL.
    ran = []
    monkeypatch.setenv("TOKSNIP_EDITOR", "code --wait")
    monkeypatch.setenv("VISUAL", "toksnip edit")
    monkeypatch.setattr(prompt_review.subprocess, "run", lambda argv, env: ran.append((argv, env)) or type("Done", (), {"returncode": 3}))
    assert cli.main(["edit", str(tmp_path / "COMMIT_EDITMSG")]) == 3
    argv, env = ran[0]
    assert argv == ["code", "--wait", str(tmp_path / "COMMIT_EDITMSG")] and "VISUAL" not in env


def test_the_prompt_files_of_both_assistants_are_known():
    names = {"/tmp/claude-501/claude-prompt-1a.md": "claude-code", "/work/app/.codex/editor/.tmpT9.md": "codex",
             "/work/.git/COMMIT_EDITMSG": None, "/work/.codex/config.toml": None}
    assert {name: prompt_review.asked_by(prompt_review.Path(name)) for name in names} == names


def test_a_prompt_that_cannot_be_shortened_stays(prompt, monkeypatch):
    monkeypatch.setattr(prompt_review, "_keys", lambda: iter(["\r"]))
    monkeypatch.setattr("app.services.compress_prompt", lambda *a, **k: 1 / 0)
    assert cli.main(["edit", str(prompt)]) == 0
    assert prompt.read_text() == LOG


@pytest.mark.parametrize("columns, rows", [(150, 45), (80, 24), (40, 12)])
def test_the_screen_fits_and_hides_terminal_codes(columns, rows):
    half = prompt_review._half(columns)
    left, right = prompt_review._wrap("\x1b[2J付款失败" * 200 + LOG, half), prompt_review._wrap("short", half)
    text, last = prompt_review.screen(left, right, 5000, 50, 2, 10**6, columns, rows)
    lines = text.split("\r\n")
    plain = [prompt_review._CONTROL.sub("", line) for line in lines]
    assert len(lines) <= rows and "\x1b[2J" not in text and last > 0
    assert all(prompt_review._width(line) <= max(columns, 82) for line in plain)
    assert all(prompt_review._width(line) <= columns for line in plain[2:-2])


def test_what_is_left_out_is_red_in_the_long_text():
    long = "keep this\nand drop\tall of this\nkeep"
    segments = [{"kind": "kept", "text": "keep this\nand "}, {"kind": "added", "text": "[...]"},
                {"kind": "removed", "text": "drop\tall of this\n"}, {"kind": "kept", "text": "keep"}]
    parts = prompt_review.removed_parts(long, "", segments)
    rows = prompt_review._wrap(long, 12, parts)
    red = "".join(r.split("\x1b[31m")[1].split("\x1b[39m")[0] for r in rows if "\x1b[31m" in r)
    assert red == "drop all of this" and rows[0].strip() == "keep this" and rows[-1].strip() == "keep"
    assert prompt_review.removed_parts("a\nbb\nc", "a\nc", segments) == [(2, 4)]


@pytest.mark.parametrize("env", [None, {}, {"VISUAL": "vim", "A": "b"}, {"EDITOR": "nano"}])
def test_on_and_off_put_the_settings_back(tmp_path, monkeypatch, env):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "with space"))
    monkeypatch.setattr(cli, "server_command", lambda: ["/a b/uvx", "--from", "toksnip", "toksnip-mcp"])
    monkeypatch.setattr(cli, "check_own_command", lambda command: None)
    monkeypatch.delenv("VISUAL", raising=False)
    monkeypatch.setenv("EDITOR", "emacs")
    mine = {"model": "opus", **({"env": env} if env else {})}
    path = tmp_path / "with space" / "settings.json"
    path.parent.mkdir()
    path.write_text(json.dumps(mine))
    for _ in range(2):
        assert cli.main(["shortcut", "on"]) == 0
    new = json.loads(path.read_text())["env"]
    assert new["TOKSNIP_EDITOR"] == {"VISUAL": "vim", "EDITOR": "nano"}.get(next(iter(env or {}), ""), "emacs")
    if os.name == "posix":
        assert shlex.split(new["VISUAL"]) == ["/a b/uvx", "--from", "toksnip~=0.4", "toksnip", "edit"]
    assert cli.main(["shortcut", "off"]) == 0
    assert json.loads(path.read_text()) == mine


def test_a_command_that_does_not_start_is_never_put_in_the_settings(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(cli, "server_command", lambda: [str(tmp_path / "gone"), "toksnip-mcp"])
    assert cli.main(["shortcut", "on"]) == 1 and cli.main(["auto", "on"]) == 1
    assert "nothing was changed" in capsys.readouterr().err and not (tmp_path / "settings.json").exists()
