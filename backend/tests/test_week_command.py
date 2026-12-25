"""What the MCP tools count on this computer, and what `toksnip week` prints from it."""
import asyncio
import sqlite3
from datetime import date, datetime, time as clock, timedelta

import pytest
from mcp import Client
from mcp.types import Implementation

from app import cli, local_stats, log_sources, mcp_server
from app.sample_log import SAMPLE_NAME


def call(tool, args, name="claude-code"):
    async def go():
        async with Client(mcp_server.mcp, client_info=Implementation(name=name, version="1")) as client:
            reply = await client.call_tool(tool, args)
            assert not reply.is_error, reply.content[0].text
            return reply.content[0].text
    return asyncio.run(go())


@pytest.fixture
def log(tmp_path, monkeypatch):
    monkeypatch.setenv("TOKSNIP_ALLOWED_DIRS", str(tmp_path))
    path = tmp_path / "acme-worker.log"
    path.write_text("\n".join(f"2026-12-25 10:00:{i % 60:02d} INFO worker {i} heartbeat ok" for i in range(300)))
    return path


def test_file_reads_are_counted_with_the_tool_that_asked(log):
    first_line = call("read_file_compressed", {"path": log.name}).split("\n")[0]
    call("read_files_compressed", {"paths": [log.name, log.name]}, name="cursor-vscode")
    rows = {r["client"]: r for r in local_stats.daily(1)}
    assert {c: r["runs"] for c, r in rows.items()} == {"claude-code": 1, "cursor-vscode": 2}
    one = rows["claude-code"]
    assert f"{one['tokens_before']:,} -> {one['tokens_after']:,} tokens" in first_line
    assert b"acme-worker" not in local_stats.path().read_bytes()
    assert b"heartbeat" not in local_stats.path().read_bytes()


def test_only_real_savings_are_counted(log):
    call("read_file_compressed", {"path": SAMPLE_NAME})  # a demonstration
    call("compress_prompt", {"text": "Please kindly summarize this in order to save time."})  # already paid for
    assert local_stats.daily(1) == []


def test_commands_and_remote_logs_are_counted(log, monkeypatch):
    mcp_server.run_command_compressed("python3 -c \"print('INFO ok\\n' * 200)\"")
    monkeypatch.setattr(log_sources, "loki_lines", lambda *a: ["INFO ok"] * 200)
    mcp_server.loki_logs_compressed('{app="api"}')
    assert [(r["runs"], r["client"]) for r in local_stats.daily(1)] == [(2, None)]


def test_the_context_argument_is_not_shown_to_the_model():
    async def go():
        async with Client(mcp_server.mcp) as client:
            return (await client.list_tools()).tools
    for tool in asyncio.run(go()):
        assert "ctx" not in tool.input_schema.get("properties", {})


def test_a_stats_problem_does_not_break_a_read(log, monkeypatch, tmp_path):
    blocked = tmp_path / "file"
    blocked.write_text("")
    monkeypatch.setenv("TOKSNIP_STATS_DB", str(blocked / "stats.db"))
    assert "tokens" in call("read_file_compressed", {"path": log.name})


def add(day, before, after, source="mcp", client="claude-code"):
    local_stats.record(source, "logs", "gpt-4o", before, after, (), client)
    at = int(datetime.combine(day, clock(12)).timestamp())
    with sqlite3.connect(local_stats.path()) as conn:
        conn.execute("UPDATE runs SET at = ? WHERE id = (SELECT max(id) FROM runs)", (at,))


def test_week_totals(capsys):
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    add(monday - timedelta(days=8), 9999, 0)     # two weeks ago
    add(monday - timedelta(days=1), 700, 0)      # last Sunday
    add(monday - timedelta(days=7), 300, 0)      # last week's Monday
    add(monday, 4000, 1000)
    add(monday, 2000, 1000, client="cursor-vscode")
    add(today, 1000, 500, source="shortcut", client=None)
    assert cli.main(["week"]) == 0
    out = capsys.readouterr().out
    assert "4,500 tokens saved, 64% shorter, in 3 runs. All of last week: 1,000 tokens saved." in out
    lines = [" ".join(line.split()) for line in out.splitlines()]
    assert {"Claude Code 3,000", "Cursor 1,000", "Mac app 500"} <= set(lines)
    assert out.isascii() and "not your bill" in out


def test_week_when_empty_grown_or_damaged(capsys):
    assert cli.main(["week"]) == 0
    assert "Nothing counted yet. Nothing was counted last week." in capsys.readouterr().out
    assert not local_stats.path().exists()
    add(date.today(), 100, 110)
    cli.main(["week"])
    assert "10 tokens added, 10% longer, in 1 run." in capsys.readouterr().out
    local_stats.path().write_bytes(b"not a database" * 100)
    assert cli.main(["week"]) == 1
    assert "Could not use the counts" in capsys.readouterr().err


def test_turning_counting_off_and_clearing(log, capsys):
    call("read_file_compressed", {"path": log.name})
    assert cli.main(["week", "--off"]) == 0
    call("read_file_compressed", {"path": log.name})
    assert local_stats.daily(1)[0]["runs"] == 1
    cli.main(["week"])
    assert "Counting is off" in capsys.readouterr().out
    assert cli.main(["week", "--clear"]) == 0 and local_stats.daily(1) == []
    assert cli.main(["week", "--on"]) == 0 and local_stats.enabled()
