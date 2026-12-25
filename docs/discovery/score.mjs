// No external requests. Score one observation per question, system and date.
import { readFile } from "node:fs/promises";
import assert from "node:assert/strict";
const questions = JSON.parse(await readFile(new URL("./questions.json", import.meta.url)));
const [file, system] = process.argv.slice(2);
if (file === "--template") {
  assert.ok(system, "Choose a system name");
  console.log(JSON.stringify(questions.map(([id]) => ({
    date: new Date().toISOString().slice(0, 10), system, id, mentioned: null, citedUrl: null, accurate: null,
  })), null, 2));
} else {
  const observations = JSON.parse(await readFile(file));
  const groups = new Map();
  const seen = new Set();
  for (const { date, system, id, mentioned, citedUrl, accurate } of observations) {
    const index = questions.findIndex(([key]) => key === id);
    assert.ok(index >= 0 && /^\d{4}-\d{2}-\d{2}$/.test(date) && system, "Unknown question, date or system");
    const key = JSON.stringify([date, system, id]);
    assert.ok(!seen.has(key), "Duplicate observation for " + id);
    seen.add(key);
    if (mentioned === null && citedUrl === null && accurate === null) continue;
    assert.equal(typeof mentioned, "boolean");
    assert.ok([null, true, false].includes(accurate));
    if (citedUrl !== null) {
      const url = new URL(citedUrl);
      assert.ok(url.protocol === "https:" && !url.username && !url.password && !url.search, "Only clean HTTPS source URLs");
      assert.ok(["toksnip.com", "toksnip.vercel.app"].includes(url.hostname) ||
        (url.hostname === "github.com" && /^\/Aryan-Arora\/prompttoken(\/|$)/i.test(url.pathname)) ||
        (url.hostname === "pypi.org" && /^\/project\/toksnip(-sdk)?(\/|$)/.test(url.pathname)), "Unrecognized first-party source");
    }
    const group = [date, system, index < 6 ? "unbranded" : "branded"].join(" · ");
    if (!groups.has(group)) groups.set(group, { answered: 0, mentions: 0, citations: 0, reviewed: 0, errors: 0 });
    const score = groups.get(group);
    score.answered++;
    if (mentioned) score.mentions++;
    if (citedUrl) score.citations++;
    if (accurate !== null) score.reviewed++;
    if (accurate === false) score.errors++;
  }
  if (!groups.size) console.log("No completed observations.");
  else console.table(Object.fromEntries(groups));
}
