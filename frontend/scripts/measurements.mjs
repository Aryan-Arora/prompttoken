// Regenerate only after checking that the immutable GitHub links below contain
// the exact same runs. Publish aggregates only, never source logs or prompts.
import assert from "node:assert/strict";
import { readFile, writeFile } from "node:fs/promises";

const revision = "58063533740aea0a4a458703ed5e7cbcff0d1d36";
const github = "https://github.com/Aryan-Arora/prompttoken/blob/" + revision + "/backend/";
const input = async name => JSON.parse(await readFile(new URL("../../backend/results/" + name + ".json", import.meta.url)));
const log = await input("logs_loghub_2k");
const prompts = await input("prose_ifeval_test_n271");
const tool = await input("mcp_file_tool_savings");
const source = (file, code) => ({
  results: github + "results/" + file + ".json",
  method: github + "app/" + code + ".py",
});
const methods = {
  ll2_safe_light: "LLMLingua-2 · Light",
  lm_safe_medium: "Safe LM pruning · Medium",
  random_medium: "Random removal · Medium",
};
const data = {
  tokenizer: "o200k_base",
  scope: "Fixed experiments. Savings are relative to original input. Only IFEval measures instruction following.",
  logs: {
    ...source("logs_loghub_2k", "logs_eval"),
    date: log.meta.date,
    scope: "LogHub 2k samples. Fixed inputs, no answer model, sampling seed or confidence interval. No measure of debugging accuracy.",
    rows: Object.entries(log.sets).map(([name, { lines, tokens, levels }]) => ({
      name, lines, tokens, lightSavedPct: levels.light.tokens_saved_pct,
      mediumSavedPct: levels.medium.tokens_saved_pct,
      mediumDistinctWarningsOrErrorsLost: levels.medium.warning_error_messages_lost,
    })),
  },
  prompts: {
    ...source("prose_ifeval_test_n271", "prose_eval"),
    date: prompts.meta.date, dataset: "IFEval", split: prompts.meta.split, seed: 0,
    n: prompts.meta.n, answerModel: prompts.meta.answer_model,
    metric: "Fraction of instructions followed. Retained = score / original. 95% paired bootstrap interval, 2000 resamples.",
    baseline: prompts.methods.original.instructions_followed,
    rows: Object.entries(methods).map(([id, name]) => {
      const m = prompts.methods[id];
      return { id, name, savedPct: m.tokens_saved_pct, score: m.instructions_followed,
        retained: m.retained, retainedCI95: m.retained_ci95 };
    }),
  },
  mcp: {
    ...source("mcp_file_tool_savings", "mcp_savings"),
    scope: "Ten fixed inputs. File text versus tool arguments and reply. Excludes the tool description (about 300 tokens). No answer model, sampling seed or confidence interval.",
    rows: tool.rows, total: tool.total,
  },
};
const file = new URL("../src/measurements.json", import.meta.url);
const text = JSON.stringify(data, null, 2) + "\n";
if (process.argv.includes("--write")) await writeFile(file, text);
else assert.equal(await readFile(file, "utf8"), text, "Review results before updating the public measurements");
console.log("Checked LogHub, IFEval and MCP aggregate results.");
