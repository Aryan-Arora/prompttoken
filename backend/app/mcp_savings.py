"""How many tokens does the conversation pay, with and without the file-reading MCP tool?

Without: the model reads the file itself, so the whole text enters the conversation.
With:    the model sends a tool call (the file name) and receives the tool's reply.
Counted with o200k_base on the exact JSON the MCP server returns. Inputs: the 8 LogHub 2k samples
(not committed), one real pytest run of this repository, and a public-domain-style generated handbook
with a question. Run: python -m app.mcp_savings
"""
import asyncio
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from mcp import Client

ROOT = Path(__file__).resolve().parent.parent


def count(text):
    from . import tokenizers
    return tokenizers.tokenize(text, "gpt-4o")["count"]


async def measure(cases):
    from .mcp_server import mcp
    rows = []
    async with Client(mcp) as client:
        for name, path, args in cases:
            reply = await client.call_tool("read_file_compressed", {"path": str(path), **args})
            text = reply.content[0].text
            assert not reply.is_error, text
            without = count(Path(path).read_text(errors="replace"))
            with_tool = count(json.dumps({"path": str(path), **args})) + count(text)
            rows.append({"input": name, "without_tool": without, "with_tool": with_tool,
                         "saved_pct": round(100 * (1 - with_tool / without), 1)})
    return rows


def main():
    work = Path(tempfile.mkdtemp())
    os.environ["TOKSNIP_ALLOWED_DIRS"] = f"{work}{os.pathsep}{ROOT / 'data' / 'loghub'}"
    cases = [(f.name.split("_")[0] + " log", f, {}) for f in sorted((ROOT / "data" / "loghub").glob("*_2k.log"))]
    run = subprocess.run([sys.executable, "-m", "pytest", "-v", "-p", "no:cacheprovider"], cwd=ROOT,
                         capture_output=True, text=True)
    (work / "pytest.out").write_text(run.stdout + run.stderr)
    cases.append(("pytest -v output", work / "pytest.out", {}))
    doc = " ".join(f"Section {i} describes how department {i} handles requests, reviews and records."
                   for i in range(300)) + " The warehouse in Leeds is managed by Priya Nandakumar."
    (work / "handbook.md").write_text(doc)
    cases.append(("handbook + question", work / "handbook.md", {"query": "Who manages the warehouse in Leeds?"}))
    rows = asyncio.run(measure(cases))
    total_without = sum(r["without_tool"] for r in rows)
    total_with = sum(r["with_tool"] for r in rows)
    result = {"meta": {"experiment": "conversation tokens with and without read_file_compressed",
                       "counter": "o200k_base", "note": "does not include the tool description in the "
                       "system prompt (paid once per conversation, about 300 tokens)"},
              "rows": rows, "total": {"without_tool": total_without, "with_tool": total_with,
                                      "saved_pct": round(100 * (1 - total_with / total_without), 1)}}
    (ROOT / "results" / "mcp_file_tool_savings.json").write_text(json.dumps(result, indent=2))
    for r in rows:
        print(f"{r['input']:22} {r['without_tool']:>7} -> {r['with_tool']:>6}  ({r['saved_pct']}% saved)")
    print("total", result["total"])


if __name__ == "__main__":
    main()
