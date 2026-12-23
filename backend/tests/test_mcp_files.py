import asyncio
import json
import sys
import zipfile

import pytest
from mcp import Client
from mcp.server.mcpserver.exceptions import ToolError

from app import file_reader, mcp_server, services, tokenizers


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setenv("TOKSNIP_ALLOWED_DIRS", str(tmp_path))
    return tmp_path


def parse(reply):
    """(tokens before, tokens after, summary line, text) from a plain-text tool reply."""
    import re
    summary, _, text = reply.partition("\n")
    before, after = (int(x.replace(",", "")) for x in re.search(r": ([\d,]+) -> ([\d,]+) tokens", summary).groups())
    return before, after, summary, text


def _log(n=400, slow_at=200):
    rows = [f"2026-12-08 10:{i // 60:02d}:{i % 60:02d} INFO served path=/api/items status=200 duration_ms={40000 if i == slow_at else 30 + i % 40}"
            for i in range(n)]
    rows.insert(300, "2026-12-08 10:05:01 ERROR payment worker failed: connection refused by db-42.internal:5432")
    return "\n".join(rows)


def test_a_log_file_comes_back_short_with_the_error_and_the_slow_request(folder):
    (folder / "app.log").write_text(_log())
    before, after, summary, text = parse(mcp_server.read_file_compressed(path="app.log"))
    assert "db-42.internal:5432" in text and "duration_ms=40000" in text
    assert after < 0.2 * before and "every distinct warning and error kept" in summary


def test_a_document_with_a_question_keeps_the_answer(folder):
    doc = " ".join(f"Section {i} describes the policy of department {i} in plain words." for i in range(60))
    doc += " The warehouse in Leeds is managed by Priya Nandakumar."
    (folder / "handbook.md").write_text(doc)
    before, after, summary, text = parse(mcp_server.read_file_compressed(path="handbook.md", query="Who manages the warehouse in Leeds?"))
    assert "Priya Nandakumar" in text and after < before


def test_word_and_pdf_files_are_read(folder):
    body = "".join(f"<w:p><w:r><w:t>Paragraph {i} about shipping &amp; returns.</w:t></w:r></w:p>" for i in range(5))
    with zipfile.ZipFile(folder / "notes.docx", "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="x"><w:body>{body}</w:body></w:document>')
    assert "shipping & returns" in mcp_server.read_file_compressed(path="notes.docx")

    pytest.importorskip("pypdf")
    from pypdf import PdfWriter
    writer = PdfWriter()
    writer.add_blank_page(200, 200)
    with open(folder / "scan.pdf", "wb") as handle:
        writer.write(handle)
    with pytest.raises(ToolError, match="scan"):
        mcp_server.read_file_compressed(path="scan.pdf")


def test_files_outside_the_allowed_folder_and_secrets_are_refused(folder, tmp_path_factory):
    outside = tmp_path_factory.mktemp("outside") / "other.txt"
    outside.write_text("hello")
    with pytest.raises(ToolError, match="outside the folders"):
        mcp_server.read_file_compressed(path=str(outside))
    with pytest.raises(ToolError, match="outside the folders"):
        mcp_server.read_file_compressed(path="../" + outside.parent.name + "/other.txt")
    for name in (".env", "server.pem", "id_rsa", ".env.production"):
        (folder / name).write_text("TOKEN=abc")
        with pytest.raises(ToolError, match="secret"):
            mcp_server.read_file_compressed(path=name)
    (folder / ".ssh").mkdir()
    (folder / ".ssh" / "config").write_text("Host x")
    with pytest.raises(ToolError, match="secret"):
        mcp_server.read_file_compressed(path=".ssh/config")


def test_a_symlink_cannot_escape_the_allowed_folder(folder, tmp_path_factory):
    secret = tmp_path_factory.mktemp("elsewhere") / "notes.txt"
    secret.write_text("private")
    (folder / "link.txt").symlink_to(secret)
    with pytest.raises(ToolError, match="outside the folders"):
        mcp_server.read_file_compressed(path="link.txt")


def test_binary_and_tail_lines(folder):
    (folder / "blob.txt").write_bytes(b"ab\x00cd")
    with pytest.raises(ToolError, match="text file"):
        mcp_server.read_file_compressed(path="blob.txt")
    (folder / "long.txt").write_text("\n".join(f"line {i} with some words" for i in range(100)))
    text = parse(mcp_server.read_file_compressed(path="long.txt", tail_lines=3))[3]
    assert "line 99" in text and "line 96" not in text


def test_several_files_at_once(folder):
    (folder / "a.log").write_text(_log())
    (folder / "b.txt").write_text("Please kindly summarize the report in order to save time. " * 20)
    reply = mcp_server.read_files_compressed(paths=["a.log", "b.txt"])
    before, after, summary, _ = parse(reply)
    assert summary.startswith("[toksnip] 2 files") and after < before and reply.count("[toksnip]") == 3


def test_the_tool_round_trip_costs_far_fewer_tokens_than_the_file(folder):
    """What the conversation pays: the tool call (a file name) plus the reply, against the file itself."""
    text = _log(2000)
    (folder / "big.log").write_text(text)

    async def call():
        async with Client(mcp_server.mcp) as client:
            reply = await client.call_tool("read_file_compressed", {"path": "big.log"})
            return reply.content[0].text

    reply = asyncio.run(call())
    count = lambda value: tokenizers.tokenize(value, "gpt-4o")["count"]
    conversation = count(json.dumps({"path": "big.log"})) + count(reply)
    assert conversation < 0.15 * count(text)


def test_commands_are_off_unless_enabled(folder):
    """Checked in fresh processes: whether the tool exists is decided when the server starts."""
    import os
    import subprocess

    probe = ("import asyncio; from mcp import Client; from app.mcp_server import mcp\n"
             "async def go():\n    async with Client(mcp) as c:\n"
             "        print(sorted(t.name for t in (await c.list_tools()).tools))\n"
             "asyncio.run(go())")
    for value, expected in (("", False), ("1", True)):
        env = {**os.environ, "TOKSNIP_ENABLE_COMMANDS": value}
        out = subprocess.run([sys.executable, "-c", probe], env=env, capture_output=True, text=True,
                             cwd=str(__import__("pathlib").Path(mcp_server.__file__).parents[1]), check=True).stdout
        assert ("run_command_compressed" in out) is expected


def test_command_output_is_compacted_and_failures_kept(folder):
    script = folder / "noisy.py"
    script.write_text("import sys\nfor i in range(500): print(f'test_case_{i} PASSED in 0.0{i % 9}s')\n"
                      "print('test_payment FAILED: AssertionError: expected 200, got 503')\nsys.exit(1)\n")
    before, after, summary, text = parse(mcp_server.run_command_compressed(command=f"{sys.executable} noisy.py"))
    assert "exit code 1" in summary and "test_payment FAILED" in text
    assert after < 0.2 * before
    with pytest.raises(services.ServiceInputError):
        mcp_server.run_command_compressed(command="ls", cwd="../..")
    slow = mcp_server.run_command_compressed(command=f"{sys.executable} -c \"import time; print('started'); time.sleep(5)\"",
                                             timeout_seconds=1)
    assert "timed out" in parse(slow)[2]


def test_passing_test_lines_collapse_and_failures_stay(folder):
    lines = [f"tests/test_mod_{i}.py::test_case_{i} PASSED  [{i}%]" for i in range(120)]
    lines.insert(60, "tests/test_pay.py::test_refund FAILED  [50%]")
    (folder / "pytest.out").write_text("\n".join(lines))
    before, after, _, text = parse(mcp_server.read_file_compressed(path="pytest.out"))
    assert "test_refund FAILED" in text and after < 0.3 * before
