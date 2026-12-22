"""Benchmark tools in MCP (checklist M3). Off by default; TOKSNIP_ENABLE_BENCHMARKS=1 lists them."""
import asyncio
import importlib.util

import pytest
from mcp import Client
from mcp.server import MCPServer

from app import benchmark_jobs, mcp_server, result_store
from app.api_models import RunRequest

SQUAD = "squad_n200_seed0_distilbert-base-cased-distilled-squad.json"
TOOLS = {"list_benchmark_results", "get_benchmark_result", "start_benchmark", "get_benchmark_run"}


@pytest.fixture(scope="module")
def server():
    server = MCPServer("Toksnip benchmarks")
    mcp_server.add_benchmark_tools(server)
    return server


def call(server, tool, **arguments):
    async def go():
        async with Client(server) as client:
            return await client.call_tool(tool, arguments)

    return asyncio.run(go())


def tools(server):
    async def go():
        async with Client(server) as client:
            return {t.name: t for t in (await client.list_tools()).tools}

    return asyncio.run(go())


def test_the_tools_are_off_by_default(monkeypatch):
    assert not TOOLS & set(tools(mcp_server.mcp))
    monkeypatch.delenv("TOKSNIP_ENABLE_BENCHMARKS", raising=False)
    assert not mcp_server._benchmarks_enabled()
    monkeypatch.setenv("TOKSNIP_ENABLE_BENCHMARKS", "1")
    assert mcp_server._benchmarks_enabled()


def test_every_tool_says_it_is_not_about_one_prompt(server):
    listed = tools(server)
    assert set(listed) == TOOLS
    for name in TOOLS:
        assert "one prompt" in " ".join(listed[name].description.split()) or "user's own prompt" in " ".join(
            listed[name].description.split())
        assert listed[name].annotations.read_only_hint is (name != "start_benchmark")
    assert not any(word in name for name in listed for word in ("paste", "send", "forward", "replace", "submit"))


def test_list_matches_the_website_and_says_what_it_is_evidence_of(server):
    reply = call(server, "list_benchmark_results").structured_content
    assert [r["name"] for r in reply["results"]] == [r["name"] for r in result_store.list_results()]
    assert "not a quality measurement of any single prompt" in reply["evidence_scope"]
    squad = next(r for r in reply["results"] if r["name"] == SQUAD)
    assert squad["n"] == 200 and squad["seed"] == 0 and squad["answer_model"]
    only = call(server, "list_benchmark_results", task="security").structured_content["results"]
    assert only and {r["kind"] for r in only} == {"security"}


def test_result_has_the_baseline_and_intervals(server):
    reply = call(server, "get_benchmark_result", name=SQUAD).structured_content
    recorded = result_store.get_result(SQUAD)
    assert reply["meta"] == recorded["meta"]
    assert reply["methods"]["original"]["score"] == recorded["methods"]["original"]["score"]
    for name, row in reply["methods"].items():
        assert row["quality_retained_ci95"] == recorded["methods"][name]["quality_retained_ci95"]
        assert row["worst_examples"] == []
    assert "not a quality measurement of any single prompt" in reply["evidence_scope"]
    more = call(server, "get_benchmark_result", name=SQUAD, examples=2).structured_content
    assert any(row["worst_examples"] for row in more["methods"].values())


@pytest.mark.parametrize("name", ["nope.json", "../pyproject.toml", "../results/" + SQUAD])
def test_unknown_or_outside_names_are_refused(server, name):
    reply = call(server, "get_benchmark_result", name=name)
    assert reply.is_error and "No benchmark result named" in reply.content[0].text


def test_start_explains_missing_packages(server, monkeypatch):
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: None)
    reply = call(server, "start_benchmark")
    assert reply.is_error and "requirements-ml.txt" in reply.content[0].text


def test_start_and_follow_a_run(server, monkeypatch):
    seen = []

    def finish(job_id, req):  # stands in for the real run, which downloads models
        seen.append(req)
        benchmark_jobs._jobs[job_id].update(status="done", done=req.n, result_name=SQUAD)

    monkeypatch.setattr(importlib.util, "find_spec", lambda name: object())
    monkeypatch.setattr(benchmark_jobs, "_run", finish)
    monkeypatch.setattr(benchmark_jobs, "_jobs", {})
    started = call(server, "start_benchmark", task="boolq", n=10, seed=3).structured_content
    assert seen == [RunRequest(task="boolq", n=10, seed=3)]
    run = call(server, "get_benchmark_run", run_id=started["id"]).structured_content
    assert run["status"] == "done" and run["result_name"] == SQUAD
    assert "not a quality measurement of any single prompt" in run["evidence_scope"]
    assert call(server, "start_benchmark", model="someone/else").is_error
    assert call(server, "start_benchmark", n=2).is_error
    assert call(server, "get_benchmark_run", run_id="unknown").is_error


def test_start_takes_the_same_input_as_the_api(server):
    ours = tools(server)["start_benchmark"].input_schema["properties"]
    api = RunRequest.model_json_schema()["properties"]
    assert set(ours) == set(api)
    for field in api:
        for key in ("default", "enum", "minimum", "maximum"):
            assert ours[field].get(key) == api[field].get(key), (field, key)
