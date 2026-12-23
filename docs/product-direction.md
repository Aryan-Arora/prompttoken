# Toksnip product direction

## Positioning

Toksnip is a prompt analysis, compression, and evaluation tool for developers. It helps developers see how a prompt tokenizes, remove unnecessary tokens, preserve exact instructions, and measure where compression affects answer quality.

It is not a RAG product. Retrieval context is one supported use case alongside:

- system prompts and reusable instruction blocks;
- agent context and tool instructions;
- API request payloads;
- local prompt debugging;
- benchmark and CI regression checks.

## Product surfaces

The product should expose one set of application operations through several interfaces:

1. **Web and Mac workspace** for interactive analysis, compression, and benchmark review.
2. **FastAPI** for scripts, internal tools, and product integrations.
3. **MCP server** for coding agents and MCP-compatible clients.

The first local MCP server is implemented for repository-backed development installs. It is a thin adapter over the same application service used by FastAPI; compression logic is not copied into the MCP layer. Public packaging and benchmark tools are not shipped yet.

## Proposed MCP tools

The initial MCP surface should stay small and map to existing product operations:

- `analyze_prompt`: token counts, token boundaries, and lint findings.
- `compress_prompt`: compressed prompt, protected-span result, diff, risk findings, and token savings.
- `list_benchmark_results`: available recorded benchmark runs and their metadata.
- `get_benchmark_result`: one recorded run, including baseline, confidence intervals, and affected examples.
- `start_benchmark`: an explicitly requested long-running evaluation, with dataset, sample size, seed, answer model, and tokenizer.
- `get_benchmark_run`: progress and final result for a started evaluation.

Quality-retained figures belong only to benchmark results. `compress_prompt` must never describe answer quality as measured for a single prompt.

## Architecture sequence

1. **Done:** extract framework-independent Analyze and Compress services from `backend/app/main.py`.
2. **Done:** keep the current prompt API contracts while routing them through those services.
3. **Done:** add the initial MCP adapter, structured tool schemas, protected-span tests, and preview-only consent fields.
4. **Done:** extract the Benchmark service and add the recorded-result and long-running benchmark tools.
5. Package a runtime or installer so a public plugin does not require a repository checkout or Python toolchain.
6. **Done:** test FastAPI and MCP responses against shared fixtures so they cannot drift.

## Non-negotiable behavior

- Protected spans remain byte-for-byte intact, and `protected.intact` equals `protected.total`.
- Dedupe never merges sentences that differ in negations, numbers, or names.
- Benchmark reports include the baseline score, confidence intervals, sample size, and seed.
- Negative and inconclusive benchmark results remain visible.
- Prompt content stays on the backend selected by the developer unless a future hosted mode clearly states otherwise.
