import asyncio

from mcp import Client

from app.mcp_server import mcp


def run(coro):
    return asyncio.run(coro)


def test_mcp_discovers_read_only_prompt_tools():
    async def check():
        async with Client(mcp) as client:
            result = await client.list_tools()
            tools = {tool.name: tool for tool in result.tools}
            assert set(tools) == {"list_tokenizers", "analyze_prompt", "compress_prompt"}
            for tool in tools.values():
                assert tool.annotations.read_only_hint is True
            assert tools["list_tokenizers"].annotations.open_world_hint is False
            assert tools["analyze_prompt"].annotations.open_world_hint is True
            assert tools["compress_prompt"].annotations.open_world_hint is True

    run(check())


def test_mcp_compression_is_preview_only_and_protected():
    async def check():
        text = "Please summarize the report in order to save time."
        phrase = "the report"
        start = text.index(phrase)
        async with Client(mcp) as client:
            response = await client.call_tool(
                "compress_prompt",
                {
                    "text": text,
                    "protected_spans": [{"start": start, "end": start + len(phrase)}],
                    "tokenizers": ["gpt-4o"],
                },
            )

        assert response.is_error is False
        result = response.structured_content
        assert result["protected"] == {"total": 1, "intact": 1}
        assert result["approval"]["requires_user_approval"] is True
        assert result["approval"]["approved_for_use"] is False
        assert result["approval"]["inserted_or_forwarded"] is False

    run(check())
