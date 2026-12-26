"""Shorten the prompt someone is typing, show it next to the original and let them choose.

Claude Code's Ctrl+G hands the typed prompt, with every collapsed paste written out, to the program in
$VISUAL as a file, and takes back whatever the file holds afterwards. `toksnip shortcut on` puts
`toksnip edit` there. Nothing is sent to the model until the person presses Enter in Claude Code.

Codex's Ctrl+G works the same way, but Codex has no setting for its editor: VISUAL has to be set in the shell.
"""
import os
import re
import shlex
import shutil
import subprocess
import sys
import textwrap
import unicodedata
from itertools import groupby
from pathlib import Path

_CONTROL = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|[\x00-\x08\x0b-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069]")
REPLACE, KEEP, EDIT = "replace", "keep", "edit"
KEYS = {"\r": REPLACE, "\n": REPLACE, "r": REPLACE, "k": KEEP, "q": KEEP, "\x1b": KEEP, "\x03": KEEP, "e": EDIT,
        "\x1b[A": -1, "\x1b[B": 1, "\x1bOA": -1, "\x1bOB": 1, "\x1b[5~": -10, "\x1b[6~": 10, " ": 10}


# ---- What is shown ---------------------------------------------------------------------------------

def _width(text: str) -> int:
    return sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


def _wrap(text: str, width: int, removed: list[tuple[int, int]] = ()) -> list[str]:
    """`text` in rows of `width`, without terminal codes, and with the `removed` stretches in red."""
    rows, spans, at = [], list(removed), 0
    for line in text.split("\n"):
        chars, cut = [], []
        hidden = {i for m in _CONTROL.finditer(line) for i in range(*m.span())}
        for i, char in enumerate(line):
            while spans and spans[0][1] <= at + i:
                spans.pop(0)
            if i not in hidden:
                chars.append(" " if char == "\t" else char)
                cut.append(bool(spans) and spans[0][0] <= at + i)
        at += len(line) + 1
        clean = "".join(chars)
        room = width if clean.isascii() else max(1, width // 2)  # wide characters take two columns
        start = 0
        for piece in textwrap.wrap(clean, room, drop_whitespace=False, replace_whitespace=False) or [""]:
            flags = cut[start:start + len(piece)]
            start += len(piece)
            row = "".join(("\x1b[31m" if flag else "") + "".join(c for c, _ in run) + ("\x1b[39m" if flag else "")
                          for flag, run in groupby(zip(piece, flags), key=lambda pair: pair[1]))
            rows.append(row + " " * max(0, width - _width(piece)))
    return rows


def removed_parts(long: str, short: str, segments: list[dict]) -> list[tuple[int, int]]:
    """Where the words that were left out are in the long text."""
    parts, at = [], 0
    for segment in segments:
        if segment["kind"] == "added":
            continue
        end = at + len(segment["text"])
        if segment["kind"] == "removed":
            parts.append((at, end))
        at = end
    if "".join(s["text"] for s in segments if s["kind"] != "added") == long:
        return parts
    # A log's comparison does not always repeat the text exactly: go by whole lines instead.
    kept, parts, at = set(short.split("\n")), [], 0
    for line in long.split("\n"):
        if line not in kept:
            parts.append((at, at + len(line)))
        at += len(line) + 1
    return parts


def _pad(text: str, width: int) -> str:
    return text + " " * max(0, width - _width(text))


def _half(columns: int) -> int:
    return max(10, (columns - 3) // 2)


def screen(left: list[str], right: list[str], before: int, after: int, warnings: int, top: int, columns: int, rows: int) -> tuple[str, int]:
    """The whole screen as text, and the furthest it can scroll."""
    saved = round(100 * (1 - after / before)) if before else 0
    half = _half(columns)
    body = max(3, rows - 6)
    last = max(0, max(len(left), len(right)) - body)
    top = min(max(0, top), last)
    out = [f"\x1b[1mToksnip\x1b[0m  {before:,} -> {after:,} tokens, {saved}% shorter. Nothing has been sent yet."[:columns + 8], ""]
    out.append(f"\x1b[1m{_pad('LONG (red is left out)'[:half], half)}\x1b[0m | \x1b[1m{'SHORT'[:half]}\x1b[0m")
    for i in range(top, top + body):
        out.append(" | ".join(side[i] if i < len(side) else " " * half for side in (left, right)))
    care = f"The short one leaves out {warnings:,} number(s), name(s) or rule(s).  " if warnings else ""
    out.append(f"\x1b[33m{care}\x1b[0m" + ("Up/Down: scroll" if last else ""))
    out.append("\x1b[7m Enter \x1b[0m use the short one   \x1b[7m k \x1b[0m keep the long one   \x1b[7m e \x1b[0m open in your editor")
    return "\r\n".join(out), last


# ---- Keys ------------------------------------------------------------------------------------------

def _keys():
    """Yield key presses from the terminal until the caller stops."""
    if os.name == "nt":
        import msvcrt
        arrows = {"H": "\x1b[A", "P": "\x1b[B", "I": "\x1b[5~", "Q": "\x1b[6~"}
        while True:
            key = msvcrt.getwch()
            yield arrows.get(msvcrt.getwch(), "") if key in "\x00\xe0" else key
    import select
    import termios
    import tty
    fd = sys.stdin.fileno()
    was = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        while True:
            key = os.read(fd, 1)
            if not key:
                return
            if key == b"\x1b" and select.select([fd], [], [], 0.05)[0]:
                key += os.read(fd, 8)  # an arrow or page key
            yield key.decode("utf-8", "replace")
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, was)


def choose(long: str, short: str, before: int, after: int, warnings: int, removed: list) -> str:
    top, keys, wide = 0, _keys(), None
    sys.stdout.write("\x1b[?1049h\x1b[?25l")
    try:
        while True:
            size = shutil.get_terminal_size()
            if size.columns != wide:
                wide = size.columns
                left, right = _wrap(long, _half(wide), removed), _wrap(short, _half(wide))
            text, last = screen(left, right, before, after, warnings, top, size.columns, size.lines)
            sys.stdout.write("\x1b[H\x1b[2J" + text)
            sys.stdout.flush()
            action = KEYS.get(next(keys, "q"))
            if isinstance(action, int):
                top = min(max(0, top + action), last)
            elif action:
                return action
    finally:
        keys.close()
        sys.stdout.write("\x1b[?25h\x1b[?1049l")
        sys.stdout.flush()


def asked_by(path: Path) -> str | None:
    """Which assistant wrote this prompt file, going by its name. None for any other file."""
    if path.name.startswith("claude-prompt-"):
        return "claude-code"
    return "codex" if path.parts[-3:-1] == (".codex", "editor") else None


# ---- One run ---------------------------------------------------------------------------------------

def open_editor(path: Path) -> int:
    """The editor the person had before, or a plain one."""
    chosen = os.getenv("TOKSNIP_EDITOR", "").strip() or ("notepad" if os.name == "nt" else "")
    if not chosen:
        chosen = next((name for name in ("nano", "vim", "vi") if shutil.which(name)), "vi")
    # Settings written by `toksnip shortcut on` must not bring the editor straight back here.
    env = {k: v for k, v in os.environ.items() if k not in ("VISUAL", "EDITOR")}
    return subprocess.run([*shlex.split(chosen, posix=os.name != "nt"), str(path)], env=env).returncode


def edit(name: str) -> int:
    from . import local_stats, services

    path = Path(name)
    client = asked_by(path)
    if not client or not (sys.stdin.isatty() and sys.stdout.isatty()):
        return open_editor(path)
    long = path.read_text(encoding="utf-8")
    if not long.strip():
        return open_editor(path)
    print("Toksnip is shortening your prompt...", flush=True)
    try:
        result = services.compress_prompt(long, tokenizer_ids=["gpt-4o"], method="auto")
    except Exception as exc:  # too long, or a missing part: the prompt stays as it was
        print(f"Toksnip could not shorten this prompt: {exc}\nPress Enter to go back.")
        next(_keys(), None)
        return 0
    short, counts = result["compressed"], result["tokens"]["gpt-4o"]
    if counts["after"] >= counts["before"]:
        print("Nothing to shorten here. Press e to open your editor, or any other key to go back.")
        return open_editor(path) if next(_keys(), "") == "e" else 0
    action = choose(long, short, counts["before"], counts["after"], len(result["lost"]),
                    removed_parts(long, short, result["segments"]))
    if action == EDIT:
        return open_editor(path)
    if action == REPLACE:
        path.write_text(short, encoding="utf-8")
        local_stats.record("mcp", (result.get("auto") or {}).get("route"), "gpt-4o", counts["before"], counts["after"],
                           [w["code"] for w in result.get("warnings", [])], client)
    return 0


# ---- Claude Code's settings ------------------------------------------------------------------------

def _ours(value) -> bool:
    return isinstance(value, str) and "toksnip" in value and value.rstrip().endswith(" edit")


def is_on(config: dict) -> bool:
    env = config.get("env")
    return isinstance(env, dict) and _ours(env.get("VISUAL"))


def added(config: dict, command: list[str]) -> dict:
    """The settings with Toksnip as Claude Code's prompt editor. The editor it replaces is remembered."""
    env = config.get("env", {})
    if not isinstance(env, dict):
        raise ValueError("unexpected layout")
    new = {**env, "VISUAL": subprocess.list2cmdline(command) if os.name == "nt" else shlex.join(command)}
    if not is_on(config):
        mine = env.get("VISUAL") or os.getenv("VISUAL") or env.get("EDITOR") or os.getenv("EDITOR")
        if mine and not _ours(mine):
            new["TOKSNIP_EDITOR"] = mine
        if "VISUAL" in env:
            new["TOKSNIP_EDITOR_WAS_SET"] = "1"
    return {**config, "env": new}


def without(config: dict) -> dict:
    if not is_on(config):
        return config
    env = {**config["env"]}
    was, mine = env.pop("TOKSNIP_EDITOR_WAS_SET", None), env.pop("TOKSNIP_EDITOR", None)
    del env["VISUAL"]
    if was and mine:
        env["VISUAL"] = mine
    config = {**config, "env": env}
    if not env:
        del config["env"]
    return config
