"""Start an installed `toksnip-mcp` (or the command given) over stdio and call each tool once.

Used by CI on Linux, Windows and macOS: python scripts/smoke_mcp.py [command ...]
"""
import asyncio
import json
import os
import shutil
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main(command):
    params = StdioServerParameters(command=command[0], args=command[1:], env=dict(os.environ))
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            names = {tool.name for tool in (await session.list_tools()).tools}
            assert {"compress_prompt", "analyze_prompt", "list_tokenizers"} <= names, names
            reply = await session.call_tool("compress_prompt", {
                "text": "Please kindly summarize the report in order to save time.",
                "method": "auto", "tokenizers": ["gpt-4o"]})
            assert not reply.is_error, reply.content
            data = json.loads(reply.content[0].text)
            assert data["tokens"]["gpt-4o"]["saved"] > 0 and not data.get("segments"), data
            print("ok:", data["compressed"])


if __name__ == "__main__":
    command = sys.argv[1:] or [shutil.which("toksnip-mcp") or "toksnip-mcp"]
    asyncio.run(main(command))
