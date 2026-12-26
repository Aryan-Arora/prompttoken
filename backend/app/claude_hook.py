"""Shorten long logs and documents that Claude Code opens, before the model gets them.

`toksnip auto on` adds this to ~/.claude/settings.json and `toksnip auto off` takes it out. Setup does not. Claude Code then
runs `toksnip hook` after its Read tool has opened one of FILES, and sends the model what the hook returns
instead of the file (`updatedToolOutput`, https://code.claude.com/docs/en/hooks). Claude Code's own file
permissions have been applied by then. Source code never starts the hook.

Whatever goes wrong, the hook prints nothing and Claude Code carries on with the full file.
It does not see text pasted into a prompt or files named with @: a hook cannot replace a prompt.
"""
import json
import os
import re
import sys
import time
from pathlib import Path

FILES = ("log", "out", "err", "trace", "txt", "md", "markdown", "rst", "pdf")
MIN_CHARACTERS = 6_000   # about 1,500 tokens; below this there is little to save
MIN_SAVED_PCT = 20
TIMEOUT = 30  # seconds
TRANSCRIPT_WAIT = 2  # seconds
# Instructions for the assistant and lists of packages, where every line counts.
_KEEP = re.compile(r"^(?:claude|claude\.local|agents|gemini|skill|memory|.*requirements.*|constraints|cmakelists|robots|llms.*)\.(?:md|txt)$", re.I)
_WH = re.compile(r"\b(?:what|which|who|whom|whose|when|where|why|how)\b", re.I)
# Work on the whole text. Picking the sentences that match such a request would drop most of what it needs.
_WHOLE = re.compile(r"\b(?:summar\w*|overview|about|outline|review\w*|proofread\w*|typos?|grammar|translat\w*|rewrit\w*|"
                    r"rephras\w*|edit\w*|fix\w*|chang\w*|updat\w*|improv\w*|add|remov\w*|delet\w*|convert\w*|"
                    r"compar\w*|every\w*|all|list|main|key|whole|entire|say|says|contents?)\b", re.I)


# ---- Claude Code's settings file -------------------------------------------------------------------

def settings_path() -> Path:
    return Path(os.getenv("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "settings.json"


def _handlers(command: list[str]) -> list[dict]:
    # One entry per kind of file, because `if` takes a single pattern. `//` means anywhere on the disk.
    return [{"type": "command", "if": f"Read(//**/*.{kind})", "command": command[0], "args": command[1:],
             "timeout": TIMEOUT, "statusMessage": "Toksnip is shortening the file"} for kind in FILES]


def _ours(handler) -> bool:
    args = handler.get("args") if isinstance(handler, dict) else None
    return isinstance(args, list) and args[-1:] == ["hook"] and "toksnip" in " ".join(
        str(x) for x in [handler.get("command"), *args])


def is_on(config: dict) -> bool:
    return without(config) != config


def without(config: dict) -> dict:
    """The settings without Toksnip's entries; everything else stays as it is."""
    hooks = config.get("hooks")
    if not isinstance(hooks, dict):
        return config
    kept = {}
    for event, groups in hooks.items():
        if not isinstance(groups, list):
            kept[event] = groups
            continue
        left = []
        for group in groups:
            handlers = group.get("hooks") if isinstance(group, dict) else None
            if isinstance(handlers, list) and any(map(_ours, handlers)):
                handlers = [h for h in handlers if not _ours(h)]
                if not handlers:
                    continue
                group = {**group, "hooks": handlers}
            left.append(group)
        if left or not groups:
            kept[event] = left
    config = {**config, "hooks": kept}
    if not kept and hooks:
        del config["hooks"]
    return config


def added(config: dict, command: list[str]) -> dict:
    """The settings with Toksnip's entries, replacing older ones. ValueError if the layout is unknown."""
    config = without(config)
    hooks = config.get("hooks", {})
    if not isinstance(hooks, dict) or any(not isinstance(hooks.get(e, []), list) for e in ("PostToolUse", "PostToolUseFailure")):
        raise ValueError("unexpected layout")
    group = {"matcher": "Read", "hooks": _handlers(command)}
    return {**config, "hooks": {**hooks, **{event: [*hooks.get(event, []), group]
                                          for event in ("PostToolUse", "PostToolUseFailure")}}}


# ---- One run ---------------------------------------------------------------------------------------

def question_from(transcript: str | None, prompt_id: str | None = None) -> str:
    """The question in the message being answered, or "" when there is none or it is about the whole text.
    The transcript's format is Claude Code's own, so anything unfamiliar counts as no question."""
    until = time.monotonic() + TRANSCRIPT_WAIT
    while True:
        message = _latest_message(transcript, prompt_id)
        if message is not None or not prompt_id or time.monotonic() > until:
            return question_in(message or "")
        time.sleep(0.1)  # Claude Code writes the transcript in the background, sometimes after the hook starts


def _latest_message(transcript: str | None, prompt_id: str | None) -> str | None:
    try:
        rows = Path(transcript).read_text(encoding="utf-8", errors="replace").splitlines()
    except (OSError, TypeError):
        return None
    for line in reversed(rows):
        if '"user"' not in line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not isinstance(row, dict) or row.get("type") != "user" or row.get("isMeta") or row.get("isSidechain"):
            continue
        content = (row.get("message") or {}).get("content")
        if isinstance(content, list):
            if any(isinstance(p, dict) and p.get("type") == "tool_result" for p in content):
                continue
            content = "\n".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") == "text")
        if prompt_id and row.get("promptId") != prompt_id:
            return None  # an earlier message: the one being answered is not written yet
        return content if isinstance(content, str) else None
    return None


def question_in(message: str) -> str:
    """Only a short message that asks one thing: a wrong guess would drop text the task needs."""
    message = " ".join(message.split())
    if len(message) > 300 or not _WH.search(message) or _WHOLE.search(message) or message.count("?") > 1:
        return ""
    return message


def shorten(path: Path, find_question):
    """(note and text for the model, line for the person), or None to leave the file alone."""
    from . import file_reader, local_stats, logs, services

    if _KEEP.match(path.name) or ".claude" in path.parts:
        return None
    text = file_reader.text_of(path)
    is_log = path.suffix.lower() in file_reader.LOG_SUFFIXES or logs.looks_like_log(text)
    pdf = path.suffix.lower() == ".pdf"
    if len(text) < MIN_CHARACTERS:
        return None
    question = "" if is_log else find_question()
    if not (is_log or question):
        return None
    result = services.compress_prompt(text, tokenizer_ids=["gpt-4o"], method="logs" if is_log else "auto",
                                      query=question,
                                      max_characters=2_000_000 if is_log else services.MAX_TEXT_CHARACTERS)
    counts = result["tokens"]["gpt-4o"]
    if counts["saved_pct"] < MIN_SAVED_PCT:
        return None
    route = "logs" if is_log else (result.get("auto") or {}).get("route")
    local_stats.record("mcp", route, "gpt-4o", counts["before"], counts["after"],
                       [w["code"] for w in result.get("warnings", [])], "claude-code")
    size = f"from {counts['before']:,} to {counts['after']:,} tokens"
    what = ("Repeated lines are collapsed; every distinct warning and error is kept." if is_log
            else f'Only the parts that match this question are kept: "{question}".')
    more = "pages" if pdf else "offset and limit"
    note = (f"[Toksnip shortened this file {size}. {what} Line numbers here are not the file's. If something seems "
            f"to be missing, or before you edit or quote it, use Read with {more} to get the original text."
            f"{' Images and layout are left out.' if pdf else ''}]")
    return f"{note}\n{result['compressed']}", f"Toksnip shortened {path.name} {size}"


def respond(event: dict) -> dict | None:
    asked = event.get("tool_input") or {}
    if event.get("tool_name") != "Read" or any(asked.get(k) for k in ("offset", "limit", "pages", "allow_large")):
        return None  # Claude asked for the exact text
    if event.get("hook_event_name") == "PostToolUseFailure":
        if "exceeds maximum" not in str(event.get("error")):
            return None
        return {"hookSpecificOutput": {"hookEventName": "PostToolUseFailure", "additionalContext": (
            "Toksnip's read_file_compressed tool can read this whole file and return a shortened version. "
            "Pass the user's question as query if it is a document.")}}
    path = Path(asked["file_path"])
    short = shorten(path, lambda: question_from(event.get("transcript_path"), event.get("prompt_id")))
    if not short:
        return None
    lines = short[0].count("\n") + 1
    return {"systemMessage": short[1], "hookSpecificOutput": {
        "hookEventName": "PostToolUse",
        "updatedToolOutput": {"type": "text", "file": {
            "filePath": str(path), "content": short[0], "numLines": lines, "startLine": 1, "totalLines": lines}}}}


def run() -> int:
    try:
        reply = respond(json.loads(sys.stdin.buffer.read()))
        if reply:
            print(json.dumps(reply))
    except Exception:  # the person's work comes first: Claude Code goes on with the full file
        pass
    return 0
