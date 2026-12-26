"""The `toksnip` command.

    toksnip setup       connect Toksnip to Claude Code, Codex and Cursor, then show it working on a sample log
    toksnip try [FILE]  show what Toksnip saves on a log or command output (- reads standard input)
    toksnip week        tokens saved this week by Claude Code, Codex, Cursor and the Mac app on this computer
    toksnip auto        see, start or stop shortening long files that Claude Code opens (off until you turn it on)
    toksnip shortcut    see, add or remove Ctrl+G in Claude Code: shorten the prompt you typed, then choose
    toksnip share       see, start or stop sharing daily token savings with Toksnip (off unless you say yes)
    toksnip             the MCP server itself; Claude Code, Codex, Cursor and other tools start it this way
"""
import argparse
import asyncio
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import urllib.error
from datetime import date, timedelta
from pathlib import Path

SERVER = "toksnip"
START_TIMEOUT = 90  # seconds


class SetupProblem(Exception):
    """Something the user has to fix; the message says how."""


def server_command() -> list[str]:
    """The command an app should run to start the server, with full paths: apps opened from the Dock
    or Start menu often do not have uvx on their PATH."""
    here = Path(sys.executable).parent
    # uvx runs from a throwaway folder inside uv's cache, so that path must not be saved anywhere.
    in_uv_cache = any(part.startswith(("archive-v", "environments-v")) for part in Path(sys.prefix).parts)
    if not in_uv_cache:
        installed = shutil.which("toksnip-mcp", path=str(here))
        if installed:
            return [installed]
    uvx = shutil.which("uvx")
    if not uvx and os.getenv("UV"):
        uvx = shutil.which("uvx", path=str(Path(os.environ["UV"]).parent))
    if not uvx:
        raise SetupProblem("Could not find uvx. Install uv (https://docs.astral.sh/uv/) and run this again.")
    return [uvx, "--from", "toksnip", "toksnip-mcp"]


def check_server(command: list[str], env: dict[str, str]) -> None:
    """Start the server exactly as an app will. This also leaves uvx's download in its cache, so the
    app does not hit its own start-up time limit on the first try."""
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def handshake():
        params = StdioServerParameters(command=command[0], args=command[1:], env={**os.environ, **env})
        with open(os.devnull, "w") as quiet:
            async with stdio_client(params, errlog=quiet) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    await session.list_tools()

    try:
        asyncio.run(asyncio.wait_for(handshake(), START_TIMEOUT))
    except Exception as exc:
        raise SetupProblem("The Toksnip server did not start, so nothing was changed. "
                           f"Run this to see why: {' '.join(command)} < {os.devnull}") from exc


def find_claude() -> str | None:
    return shutil.which("claude") or next(
        (str(p) for p in (Path.home() / ".local/bin/claude", Path.home() / ".claude/local/claude") if p.is_file()), None)


def connect_claude(claude: str, command: list[str], env: dict[str, str]) -> str:
    # User scope: the default ("local") would connect Toksnip in the current folder only.
    argv = [claude, "mcp", "add", "--scope", "user"]
    for key, value in env.items():
        argv += ["--env", f"{key}={value}"]
    argv += ["--transport", "stdio", SERVER, "--", *command]
    try:
        done = subprocess.run(argv, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SetupProblem(f"could not run {claude}: {exc}") from exc
    if done.returncode == 0:
        return "connected, in every project. Undo: claude mcp remove toksnip -s user"
    said = (done.stderr + done.stdout).strip()
    if "already exists" in said:
        return ("already had a toksnip entry, so it was left as it is. To replace it: "
                "claude mcp remove toksnip -s user, then run setup again")
    raise SetupProblem(said or f"claude mcp add stopped with code {done.returncode}")


def find_codex() -> str | None:
    return shutil.which("codex")


def connect_codex(codex: str, command: list[str], env: dict[str, str]) -> str:
    """Codex keeps one list of servers for its terminal, editor and desktop versions."""
    def run(*args):
        try:
            return subprocess.run([codex, "mcp", *args], capture_output=True, text=True, timeout=60,
                                  stdin=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise SetupProblem(f"could not run {codex}: {exc}") from exc

    # `codex mcp add` replaces an entry of the same name without asking, so look first.
    if run("get", SERVER).returncode == 0:
        return ("already had a toksnip entry, so it was left as it is. To replace it: "
                "codex mcp remove toksnip, then run setup again")
    settings = [part for key, value in env.items() for part in ("--env", f"{key}={value}")]
    done = run("add", SERVER, *settings, "--", *command)
    if done.returncode == 0:
        return "connected, in every project. Undo: codex mcp remove toksnip"
    raise SetupProblem((done.stderr + done.stdout).strip() or f"codex mcp add stopped with code {done.returncode}")


def save_json(path: Path, config: dict, by_hand: str) -> None:
    target = path.resolve()  # the file may be a link into a dotfiles folder
    temporary = target.with_name(target.name + ".toksnip-tmp")
    try:
        temporary.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if target.exists():
            shutil.copymode(target, temporary)
        os.replace(temporary, target)
    except OSError as exc:
        temporary.unlink(missing_ok=True)
        raise SetupProblem(f"{path} could not be written ({exc}). To finish, {by_hand}") from exc


def _claude_settings() -> dict:
    from . import claude_hook

    path = claude_hook.settings_path()
    try:
        config = json.loads(path.read_text(encoding="utf-8-sig") or "{}") if path.exists() else {}
    except (OSError, ValueError) as exc:
        raise SetupProblem(f"{path} could not be read as JSON, so it was not changed") from exc
    if not isinstance(config, dict):
        raise SetupProblem(f"{path} has an unexpected layout, so it was not changed")
    return config


def _own_command(action: str) -> list[str]:
    """This program under its other name: `toksnip-mcp` or `uvx --from toksnip toksnip-mcp`.

    uvx prefers a copy installed with `uv tool install`, and one from before 0.4 lacks these commands,
    so the version is part of the request."""
    server = server_command()
    last = Path(server[-1])
    return [*("toksnip~=0.4" if part == "toksnip" else part for part in server[:-1]), str(last.with_name(last.name.replace("toksnip-mcp", "toksnip"))), action]


def check_own_command(command: list[str]) -> None:
    """Run it once before Claude Code is told to use it. This also lets uvx download what it needs now,
    not while someone waits for Ctrl+G."""
    try:
        done = subprocess.run([*command[:-1], "--help"], capture_output=True, text=True, timeout=START_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SetupProblem(f"Toksnip could not be started, so nothing was changed: {exc}") from exc
    if done.returncode:
        raise SetupProblem(f"Toksnip could not be started, so nothing was changed: {done.stderr.strip()[-500:]}")


SHORTCUT = "Ctrl+G shows the prompt you typed, with anything you pasted, next to a shorter version, and you choose"


def shortcut_action(action: str | None) -> int:
    from . import claude_hook, prompt_review

    config, path = _claude_settings(), claude_hook.settings_path()
    if action is None:
        print(f"The Ctrl+G shortcut in Claude Code is {'on' if prompt_review.is_on(config) else 'off'} ({path}).")
        print(f"When it is on, {SHORTCUT}.\nChange it: toksnip shortcut on, or toksnip shortcut off")
        return 0
    try:
        if action == "on":
            command = _own_command("edit")
            check_own_command(command)
            changed = prompt_review.added(config, command)
        else:
            changed = prompt_review.without(config)
    except ValueError as exc:
        raise SetupProblem(f"{path} has an unexpected layout, so it was not changed") from exc
    if changed != config:
        path.parent.mkdir(parents=True, exist_ok=True)
        save_json(path, changed, f"run toksnip shortcut {action} again")
    if action == "on":
        print(f"On from your next Claude Code session. {SHORTCUT}. Press e there for your own editor.\nUndo: toksnip shortcut off")
    else:
        print("Off. From your next session Ctrl+G opens your own editor again.")
    return 0


def auto_on() -> str:
    """Let Claude Code pass long logs and documents it opens through Toksnip, without being asked."""
    from . import claude_hook

    config, path = _claude_settings(), claude_hook.settings_path()
    command = _own_command("hook")
    check_own_command(command)
    try:
        changed = claude_hook.added(config, command)
    except ValueError as exc:
        raise SetupProblem(f"{path} has an unexpected layout, so it was not changed") from exc
    if changed != config:
        path.parent.mkdir(parents=True, exist_ok=True)
        save_json(path, changed, "run toksnip auto on again")
    return "on for long logs, text files and PDFs. Undo: toksnip auto off"


def auto_action(action: str | None) -> int:
    from . import claude_hook

    if action == "on":
        print(f"Shortening files Claude Code opens: {auto_on()}")
        print("It starts with your next Claude Code session.")
        return 0
    config = _claude_settings()
    if action == "off":
        if claude_hook.is_on(config):
            save_json(claude_hook.settings_path(), claude_hook.without(config), "run toksnip auto off again")
        print("Off. Claude Code gets every file in full, from your next session.")
        return 0
    print(f"Shortening files Claude Code opens is {'on' if claude_hook.is_on(config) else 'off'} "
          f"({claude_hook.settings_path()}).")
    print("Shortened: long logs, and long text files and PDFs when you ask a question about them.\n"
          "Not shortened: source code, text you paste, and files you name with @.\n"
          "Change it: toksnip auto on, or toksnip auto off")
    return 0


def cursor_config() -> Path:
    return Path.home() / ".cursor" / "mcp.json"


def connect_cursor(command: list[str], env: dict[str, str]) -> str:
    """Add Toksnip to Cursor's config for all projects and leave everything else in the file alone."""
    path = cursor_config()
    # Cursor does not document which folder it starts a server in, so the readable folder is explicit.
    env = {"TOKSNIP_ALLOWED_DIRS": str(Path.home()), **env}
    entry = {"type": "stdio", "command": command[0], "args": command[1:], "env": env}
    by_hand = f'add this under "mcpServers" in {path}:\n"{SERVER}": {json.dumps(entry, indent=2)}'
    config = {}
    if path.exists():
        try:
            config = json.loads(path.read_text(encoding="utf-8-sig") or "{}")
        except (OSError, ValueError) as exc:
            raise SetupProblem(f"{path} could not be read as JSON, so it was not changed. To finish, {by_hand}") from exc
    servers = config.setdefault("mcpServers", {}) if isinstance(config, dict) else None
    if not isinstance(servers, dict):
        raise SetupProblem(f"{path} has an unexpected layout, so it was not changed. To finish, {by_hand}")
    if SERVER in servers:
        return f"already had a toksnip entry, so it was left as it is. To replace it: delete it from {path}, then run setup again"
    servers[SERVER] = entry
    save_json(path, config, by_hand)
    return (f"connected, in every project. It can read files in {Path.home()}, except ones that look like "
            f"secrets. Undo or narrow that in {path}")


def show_saving(text: str, label: str) -> None:
    from . import logs, services

    if not text.strip():
        raise SetupProblem(f"{label} has no text.")
    as_log = logs.looks_like_log(text) or logs.looks_like_tool_output(text)
    limit = 2_000_000 if as_log else services.MAX_TEXT_CHARACTERS
    result = services.compress_prompt(text, tokenizer_ids=["gpt-4o"], method="logs" if as_log else "auto",
                                      max_characters=limit)
    counts = result["tokens"]["gpt-4o"]
    saved = round(100 * (1 - counts["after"] / counts["before"])) if counts["before"] else 0
    print(f"  {label}")
    print(f"  {counts['before']:,} -> {counts['after']:,} tokens, {saved}% fewer (GPT-4o token count)")
    if as_log:
        check = result["error_check"]
        print(f"  Different warnings and errors kept: {check['kept']} of {check['found']}")
    elif saved < 5:
        print("  Little to save here. Toksnip works best on long logs, test runs and build output.")


def _ask(question: str) -> bool:
    if not sys.stdin.isatty():
        return False
    try:
        return input(f"{question} [y/N] ").strip().lower() in ("y", "yes")
    except EOFError:
        return False


SHARED = "daily totals: how many runs, how many tokens were saved, and which app (such as Claude Code or Codex)"
NOT_SHARED = "Never your prompts, code, file names or commands."


def ask_to_share() -> None:
    """Ask once. Without a person at the keyboard nothing is asked and sharing stays off."""
    from . import local_stats, share

    try:
        if not sys.stdin.isatty() or share.blocked_by() or not local_stats.enabled() or share.answered():
            return
        print()
        if _ask(f"Share your token savings with Toksnip? It sends {SHARED}, with a random id for this computer.\n"
                f"{NOT_SHARED} Change it any time: toksnip share"):
            share.turn_on()
            print("Sharing is on. See exactly what is sent, or stop it: toksnip share")
        else:
            share.turn_off()
            print("Sharing is off.")
    except (sqlite3.Error, OSError):
        pass  # an unreadable counts file must not spoil setup, and it leaves sharing off


def setup(commands: bool) -> int:
    from .sample_log import SAMPLE_REQUEST, sample_log

    claude, codex, cursor = find_claude(), find_codex(), cursor_config().parent.is_dir()
    command = server_command()
    if not claude and not codex and not cursor:
        entry = {"mcpServers": {SERVER: {"command": command[0], "args": command[1:]}}}
        print("Claude Code, Codex and Cursor were not found on this computer. For another tool, add this to its MCP settings:")
        print(json.dumps(entry, indent=2))
        return 1

    if not commands:
        commands = _ask("Let your assistant run tests and builds through Toksnip, so their long output is shortened?\n"
                        "By default, these tools ask you before each command.")
    env = {"TOKSNIP_ENABLE_COMMANDS": "1"} if commands else {}

    print("Checking that Toksnip starts...")
    check_server(command, env)
    connected = 0
    for name, connect in (("Claude Code", claude and (lambda: connect_claude(claude, command, env))),
                          ("Codex", codex and (lambda: connect_codex(codex, command, env))),
                          ("Cursor", cursor and (lambda: connect_cursor(command, env)))):
        if not connect:
            continue
        try:
            print(f"{name}: {connect()}")
            connected += 1
        except SetupProblem as exc:
            print(f"{name}: not connected. {exc}")
    if not connected:
        return 1
    if claude:
        if _ask(f"Add a shortcut to Claude Code? {SHORTCUT}. It replaces Ctrl+G's usual job of opening your editor."):
            try:
                shortcut_action("on")
            except SetupProblem as exc:
                print(f"The shortcut was not added. {exc}")
        else:
            print(f"To add the Ctrl+G shortcut later: {'uvx toksnip@latest' if len(command) > 1 else 'toksnip'} shortcut on")

    print("\nWhat it does to a long log:")
    show_saving(sample_log(), "Built-in sample log")
    ask_to_share()
    print("\nNow start a new Claude Code or Codex session, or restart Cursor, and paste this:\n"
          f"  {SAMPLE_REQUEST}")
    if commands:
        print("\nThen, in your own project:\n  Run this project's tests with Toksnip's run_command_compressed, in this project's folder, and tell me what failed.")
    else:
        print("\nThen use it on a long log or saved test output of your own. To check one first:\n"
              f"  {'uvx ' if len(command) > 1 else ''}toksnip try FILE")
    print("Toksnip leaves source code as it is, so expect savings on logs and command output, not on code.")
    return 0


def try_file(path: str | None) -> int:
    from .sample_log import sample_log

    if path is None:
        show_saving(sample_log(), "Built-in sample log")
    elif path == "-":
        show_saving(sys.stdin.buffer.read().decode("utf-8", "replace"), "Standard input")
    else:
        try:
            show_saving(Path(path).expanduser().read_bytes().decode("utf-8", "replace"), path)
        except OSError as exc:
            raise SetupProblem(f"Could not read {path}: {exc.strerror}") from exc
    return 0


def _where(row: dict) -> str:
    if row["source"] != "mcp":
        return "Mac app"
    name = row["client"] or "Other tools"
    if name.lower() == "claude-code":
        return "Claude Code"
    if name.lower().startswith("codex"):
        return "Codex"
    return "Cursor" if name.lower().startswith("cursor") else name


def _change(saved: int) -> str:
    return f"{abs(saved):,} tokens {'added' if saved < 0 else 'saved'}"


def week(today: date | None = None) -> int:
    """This calendar week from Monday, in local time, from the counts kept on this computer."""
    from . import local_stats, share

    today = today or date.today()
    monday = today - timedelta(days=today.weekday())
    rows = local_stats.daily(today.weekday() + 8)  # back to last week's Monday
    current = [r for r in rows if r["day"] >= monday.isoformat()]

    def saved(some):
        return sum(r["tokens_before"] - r["tokens_after"] for r in some)

    last = [r for r in rows if r["day"] < monday.isoformat()]
    last_line = f"All of last week: {_change(saved(last))}." if last else "Nothing was counted last week."
    print(f"This week, since Monday {monday.day} {monday:%B}")
    if not current:
        print(f"  Nothing counted yet. {last_line}")
        print("  Ask Claude Code, Codex or Cursor to read a long log with Toksnip, then run this again.")
    else:
        total, before = saved(current), sum(r["tokens_before"] for r in current)
        runs = sum(r["runs"] for r in current)
        shorter = f", {abs(100 * total / before):.0f}% {'longer' if total < 0 else 'shorter'}" if before else ""
        print(f"  {_change(total)}{shorter}, in {runs:,} {'run' if runs == 1 else 'runs'}. {last_line}\n")
        days = [monday + timedelta(days=i) for i in range(today.weekday() + 1)]
        per_day = {d: saved(r for r in current if r["day"] == d.isoformat()) for d in days}
        peak = max(1, *map(abs, per_day.values()))
        for day, amount in per_day.items():
            print(f"  {day:%a} {amount:>12,}  {'#' * round(24 * max(0, amount) / peak)}".rstrip())
        print()
        places = {}
        for r in current:
            places.setdefault(_where(r), []).append(r)
        for name, some in sorted(places.items(), key=lambda item: -saved(item[1])):
            print(f"  {name:<20} {saved(some):>12,}")
    print("\nThis compares the shortened text with the full text (GPT-4o token count). It is not your bill.")
    if not local_stats.enabled():
        print("Counting is off. Turn it on with: toksnip week --on")
    print(f"Counted on this computer, without text or file names: {local_stats.path()}")
    if share.enabled():
        print("Sharing is on, so daily totals also go to Toksnip. See what is sent, or stop it: toksnip share")
    else:
        print("Nothing is sent anywhere.")
    return 0


def week_action(action: str | None) -> int:
    from . import local_stats

    try:
        if action is None:
            return week()
        if action == "clear":
            local_stats.clear()
            print("Deleted every count on this computer.")
        else:
            local_stats.set_setting("enabled", "1" if action == "on" else "0")
            if action == "on" and not local_stats.enabled():
                raise SetupProblem("TOKSNIP_STATS is set to off, so counting stays off until you remove it.")
            print("Counting is on." if action == "on" else "Counting is off. Earlier counts are kept; delete them with: toksnip week --clear")
    except (sqlite3.Error, OSError) as exc:
        raise SetupProblem(f"Could not use the counts in {local_stats.path()}: {exc}") from exc
    return 0


def share_status() -> None:
    from . import local_stats, share

    blocked, on = share.blocked_by(), share.enabled()
    print(f"Sharing is {'on' if on else 'off'}{f', because {blocked} is set' if blocked else ''}.")
    print(f"When it is on, Toksnip gets {SHARED}, with a random id for this computer. {NOT_SHARED}")
    if on:
        message = share.payload()
        print(f"\nThe next message to {share.url()}, at most one an hour:")
        print(json.dumps(message, indent=2) if message["days"] else "  Nothing to send yet.")
        if not local_stats.enabled():
            print("Counting is off, so nothing new is added. Turn it on with: toksnip week --on")
        print("\nStop sharing:                   toksnip share off"
              "\nStop and delete what was sent:  toksnip share delete"
              "\nShow it on your account page:   https://toksnip.com/account#computers-title")
    elif not blocked:
        print("Start sharing: toksnip share on")


def share_action(action: str | None, code: str | None) -> int:
    from . import local_stats, share

    try:
        if action is None:
            share_status()
        elif action == "off":
            share.turn_off()
            print("Sharing is off. Nothing more is sent. To also delete what was sent: toksnip share delete")
        elif action == "delete":
            share.delete()
            print("Sharing is off, and what this computer shared was deleted from Toksnip.")
        else:
            if share.blocked_by():
                raise SetupProblem(f"{share.blocked_by()} is set, so sharing stays off until you remove it.")
            if action == "on":
                share.turn_on()
                share_status()
            elif not code:
                raise SetupProblem("Get your code at https://toksnip.com/account, then run: toksnip share connect CODE")
            else:
                already = share.enabled()
                if not already:
                    print(f"This turns sharing on. It sends {SHARED}, with a random id for this computer. {NOT_SHARED}")
                    if not _ask("Turn it on and connect it to your account?"):
                        raise SetupProblem("Nothing was changed. To agree without a question, run toksnip share on first.")
                    share.turn_on()
                share.connect(code)
                print("Connected. This computer's shared savings now show at https://toksnip.com/account")
                try:
                    share.send()
                except OSError:
                    pass  # they go with the next try
    except urllib.error.HTTPError as exc:
        if action == "connect" and exc.code == 404:
            raise SetupProblem("That code is wrong, already used or older than 15 minutes. Get a new one at "
                               "https://toksnip.com/account") from exc
        raise SetupProblem(f"Toksnip's server answered with an error ({exc.code}). Try again later.") from exc
    except urllib.error.URLError as exc:
        raise SetupProblem(f"Could not reach {share.url()}: {exc.reason}. Try again when you are online.") from exc
    except (sqlite3.Error, OSError) as exc:
        raise SetupProblem(f"Could not finish ({exc}). Settings are kept in {local_stats.path()}") from exc
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv and not sys.stdin.isatty():
        from .mcp_server import main as serve
        serve()
        return 0

    parser = argparse.ArgumentParser(prog="toksnip", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="action")
    add = sub.add_parser("setup", help="connect Toksnip to Claude Code, Codex and Cursor")
    add.add_argument("--commands", action="store_true",
                     help="also let the assistant run commands through Toksnip (off by default)")
    one = sub.add_parser("try", help="show what Toksnip saves on a log or command output")
    one.add_argument("file", nargs="?", help="file to read, or - for standard input (default: a built-in sample)")
    weekly = sub.add_parser("week", help="show the tokens saved this week on this computer")
    choice = weekly.add_mutually_exclusive_group()
    for name, text in (("off", "stop counting"), ("on", "start counting again"), ("clear", "delete every count")):
        choice.add_argument(f"--{name}", dest="change", action="store_const", const=name, help=text)
    auto = sub.add_parser("auto", help="see, start or stop shortening long files that Claude Code opens")
    auto.add_argument("change", nargs="?", choices=("on", "off"), help="leave out to see whether it is on")
    keys = sub.add_parser("shortcut", help="see, add or remove Ctrl+G in Claude Code: shorten your prompt, then choose")
    keys.add_argument("change", nargs="?", choices=("on", "off"), help="leave out to see whether it is on")
    sub.add_parser("edit").add_argument("file")  # what Ctrl+G runs
    sub.add_parser("hook")  # what Claude Code runs after opening a file
    sharing = sub.add_parser("share", help="see, start or stop sharing daily token savings with Toksnip")
    sharing.add_argument("change", nargs="?", choices=("on", "off", "connect", "delete"),
                         help="leave out to see whether it is on and exactly what is sent")
    sharing.add_argument("code", nargs="?", help="with connect: the one-time code from your account page")
    args = parser.parse_args(argv)
    if args.action is None:
        parser.print_help()
        return 0
    # Terminal output only: hide the "PyTorch was not found" notice, which reads like an error.
    os.environ.setdefault("TRANSFORMERS_NO_ADVISORY_WARNINGS", "1")
    try:
        if args.action == "week":
            return week_action(args.change)
        if args.action == "auto":
            return auto_action(args.change)
        if args.action == "shortcut":
            return shortcut_action(args.change)
        if args.action == "edit":
            from . import prompt_review
            return prompt_review.edit(args.file)
        if args.action == "hook":
            from . import claude_hook
            return claude_hook.run()
        if args.action == "share":
            return share_action(args.change, args.code)
        return setup(args.commands) if args.action == "setup" else try_file(args.file)
    except (SetupProblem, ValueError, RuntimeError) as exc:
        print(f"toksnip: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
