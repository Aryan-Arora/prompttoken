// Run with a local Toksnip API. Only the three synthetic homepage examples are sent.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { EXAMPLES } from "../src/examples.js";
import { promptExample } from "../src/promptExample.js";

const outputs = JSON.parse(await readFile(new URL("../src/sampleOutputs.json", import.meta.url), "utf8"));
const base = process.argv[2] || "http://127.0.0.1:8000";
for (const [id, expected] of Object.entries({ prompt: promptExample, ...outputs })) {
  const sample = EXAMPLES.find(example => example.id === id);
  assert.ok(sample, `No editor example for ${id}`);
  const response = await fetch(new URL("/compress", base), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: sample.text, method: sample.method ?? "auto", level: "medium", tokenizers: ["gpt-4o"] }),
    signal: AbortSignal.timeout(60_000),
  });
  assert.ok(response.ok, `${id} returned HTTP ${response.status}`);
  const result = await response.json();
  const { before, after } = result.tokens["gpt-4o"];
  assert.deepEqual([before, after], [expected.before, expected.after], `${id} counts changed`);
  assert.equal(result.compressed, expected.compressed, `${id} output changed`);
  if (expected.removed) {
    const cuts = expected.removed.map(([start, end]) => sample.text.slice(start, end));
    const removed = result.segments.filter(part => part.kind === "removed").map(part => part.text);
    assert.deepEqual(cuts, removed, `${id} replay no longer matches the diff`);
  }
  console.log(`${id} verified (${before} → ${after})`);
}
