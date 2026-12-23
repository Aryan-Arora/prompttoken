"""MCP side of the shared API/MCP fixtures (see tests/shared_fixtures.py)."""
import asyncio

import pytest
from mcp import Client

from app.mcp_server import mcp

from .shared_fixtures import cases, comparable, ids


def call(tool, arguments):
    async def go():
        async with Client(mcp) as client:
            return await client.call_tool(tool, arguments)

    return asyncio.run(go())


@pytest.mark.parametrize("case", cases("compress"), ids=ids(cases("compress")))
def test_mcp_compress_matches_the_shared_answer(case):
    reply = call("compress_prompt", {**case["request"], "detail": "full"})
    assert not reply.is_error, reply.content
    assert comparable(reply.structured_content) == case["expected"]
    assert reply.structured_content["approval"]["requires_user_approval"] is True


@pytest.mark.parametrize("case", cases("compress"), ids=ids(cases("compress")))
def test_mcp_summary_only_leaves_the_comparison_out(case):
    reply = comparable(call("compress_prompt", case["request"]).structured_content)
    expected = {k: v for k, v in case["expected"].items() if k not in ("segments", "removed")}
    expected["lost"] = [{k: v for k, v in item.items() if k != "segment"} for item in expected["lost"]]
    assert reply == expected


@pytest.mark.parametrize("case", cases("analyze"), ids=ids(cases("analyze")))
def test_mcp_analyze_matches_the_shared_answer(case):
    reply = call("analyze_prompt", case["request"]).structured_content
    assert {k: reply[k] for k in ("results", "lint")} == case["expected"]


@pytest.mark.parametrize("case", cases("error") + cases("bad_span"), ids=ids(cases("error") + cases("bad_span")))
def test_mcp_refuses_the_same_input(case):
    reply = call("compress_prompt", case["request"])
    assert reply.is_error
    assert case["mcp_message"] in reply.content[0].text
