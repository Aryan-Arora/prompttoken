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
            assert set(tools) == {"list_tokenizers", "analyze_prompt", "compress_prompt",
                                  "read_file_compressed", "read_files_compressed"}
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


def test_compress_summary_reply_is_not_much_longer_than_the_prompt():
    from app import mcp_server, tokenizers

    text = " ".join(f"Section {i} covers the policy of department {i}, please kindly read it." for i in range(60))
    count = lambda value: tokenizers.tokenize(value, "gpt-4o")["count"]
    summary = mcp_server.compress_prompt(text=text, method="rules")
    full = mcp_server.compress_prompt(text=text, method="rules", detail="full")
    assert summary.segments is None and full.segments
    assert count(summary.model_dump_json(exclude_none=True)) < 1.5 * count(text)
