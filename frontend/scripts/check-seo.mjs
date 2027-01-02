// Inspect the bytes a crawler receives before JavaScript runs. Used at build
// time and optionally against a local preview or the public deployment.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { GUIDE_DATES, origin, pages } from "../src/search.js";

export async function checkSearchFiles(read, localBuild = false) {
  const paths = Object.keys(pages);
  const sitemap = await read("/sitemap.xml");
  const robots = await read("/robots.txt");
  const directory = await read("/llms.txt");
  const documents = new Map();
  assert.ok(robots.includes("Sitemap: " + origin + "/sitemap.xml"));
  assert.match(robots, /^User-agent: \*\s+Allow: \/\s/m);
  assert.deepEqual([...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => m[1]), paths.map(p => origin + p));
  const titles = new Set();
  const descriptions = new Set();
  const links = new Set();
  for (const path of [...paths, "/account", "/profile", "/owner", ...(localBuild ? ["/404"] : [])]) {
    const html = await read(path);
    documents.set(path, html);
    const head = html.split("</head>")[0];
    assert.equal(head.match(/<title>/g)?.length, 1, path);
    assert.equal(html.match(/<h1[ >]/g)?.length, 1, path);
    assert.doesNotMatch(html, /Loading workspace|<div hidden id="S:|<template id="B:|<!--\$[?!]-->/, path);
    assert.match(html, /<main [^>]*>[\s\S]+<h1[ >]/, path);
    const title = head.match(/<title>([^<]+)<\/title>/)?.[1];
    const description = head.match(/name="description" content="([^"]+)"/)?.[1];
    assert.ok(title && description && !titles.has(title) && !descriptions.has(description), path);
    const length = text => text.replace(/&(#x?\w+|\w+);/g, "x").length;
    assert.ok(length(title) <= 60, path + " title is over 60 characters");
    assert.ok(length(description) >= 70 && length(description) <= 160, path + " description is not 70 to 160 characters");
    titles.add(title);
    descriptions.add(description);
    if (["/account", "/profile", "/owner", "/404"].includes(path)) {
      assert.match(head, /name="robots" content="noindex"/, path);
      assert.doesNotMatch(html, /rel="canonical"|application\/ld\+json|property="og:url"/, path);
      continue;
    }
    assert.equal(head.match(/rel="canonical"/g)?.length, 1, path);
    assert.ok(head.includes('rel="canonical" href="' + origin + path + '"'), path);
    assert.ok(head.includes('property="og:url" content="' + origin + path + '"'), path);
    assert.ok(head.includes('property="og:image" content="' + origin + '/toksnip-share.png"'), path);
    assert.match(head, /name="twitter:card" content="summary_large_image"/, path);
    assert.doesNotMatch(head, /noindex/, path);
    const schema = JSON.parse(html.match(/<script type="application\/ld\+json">([^<]+)<\/script>/)?.[1]);
    assert.ok(schema["@graph"].some(node => node.url === origin + path && node.description), path);
    if (GUIDE_DATES[path]) {
      assert.ok(sitemap.includes("<loc>" + origin + path + "</loc><lastmod>" + GUIDE_DATES[path] + "</lastmod>"), path);
      assert.ok(schema["@graph"].some(node => node.dateModified === GUIDE_DATES[path]), path);
      assert.match(html, /Last checked \d/, path);
      assert.ok(directory.includes(origin + path), "llms.txt does not list " + path);
    }
    if (path === "/benchmarks") assert.match(html, /logs_loghub_2k\.json/);
    if (path === "/mcp") assert.ok(html.includes("claude mcp add toksnip -- uvx --from toksnip toksnip-mcp"));
    if (path === "/research") {
      assert.ok(schema["@graph"].some(node => node["@type"] === "Dataset" && node.distribution.contentUrl === origin + "/measurements.json"));
      assert.match(html, /prose_ifeval_test_n271\.json/);
      assert.match(html, /Safe LM pruning/);
    }
    if (path === "/log-compressor") assert.ok(html.includes("2384ms") && html.includes("502 upstream timeout"));
    if (path === "/docs") assert.match(html, /What does Toksnip do/);
    for (const [, target] of html.matchAll(/<a [^>]*href="(\/[^"]*)"/g)) {
      const link = new URL(target, origin).pathname;
      if (["/measurements.json", "/check-savings.py"].includes(link)) continue;
      assert.ok(paths.includes(link) || link === "/account", "Missing route " + link);
      links.add(link);
    }
  }
  for (const path of paths) assert.ok(links.has(path), "No internal links to " + path);
  assert.ok(directory.startsWith("# Toksnip"));
  assert.ok(!directory.includes("toksnip.vercel.app"), "llms.txt links to the old address");
  for (const [, href] of directory.matchAll(/\]\((https:\/\/[^)]+)\)/g)) {
    const { origin: host, pathname, hash } = new URL(href);
    if (host !== origin || ["/measurements.json", "/agent-ready.md"].includes(pathname)) continue;
    assert.ok(paths.includes(pathname), "Unexpected directory URL " + href);
    if (hash) assert.ok(documents.get(pathname).includes('id="' + hash.slice(1) + '"'), "Missing anchor " + href);
  }
  const agents = await read("/agent-ready.md");
  assert.ok(agents.startsWith("# Set up Toksnip") && agents.includes("## Rules"));
  for (const rule of ["uvx toksnip@latest setup < /dev/null", "wait for a yes", "Never answer it for them", "Never ask for a key in the chat"]) {
    assert.ok(agents.replace(/\s+/g, " ").includes(rule), "agent-ready.md no longer says: " + rule);
  }
  assert.ok(documents.get("/").includes(origin + "/agent-ready.md"), "The home page lost its agent prompt");
  for (const [href] of agents.matchAll(/https:\/\/toksnip\.com[^\s)`"]*/g)) {
    const { pathname, hash } = new URL(href.replace(/[.,:]$/, ""));
    if (pathname === "/agent-ready.md" || pathname.startsWith("/api/")) continue;
    assert.ok([...paths, "/account"].includes(pathname), "Unexpected agent setup URL " + href);
    if (hash) assert.ok(documents.get(pathname).includes('id="' + hash.slice(1) + '"'), "Missing anchor " + href);
  }
  // MCP directories read this file to list the local server.
  const catalog = JSON.parse(await read("/.well-known/ai-catalog.json"));
  const listed = catalog.entries[0].data;
  assert.equal(catalog.host.identifier, origin);
  assert.equal(listed.name, "io.github.Aryan-Arora/toksnip");
  assert.equal(listed.packages[0].version, listed.version, "ai-catalog.json versions differ");
  const measurements = JSON.parse(await read("/measurements.json"));
  assert.equal(measurements.logs.rows.length, 8);
  assert.equal(measurements.prompts.n, 271);
  assert.equal(measurements.mcp.rows.length, 10);
  const image = await read("/toksnip-share.png");
  assert.equal(image.toString("ascii", 1, 4), "PNG");
  assert.deepEqual([image.readUInt32BE(16), image.readUInt32BE(20)], [1200, 630]);
  console.log("Verified search metadata, visible HTML, internal links, exclusions, sitemap and social image.");
}

export function checkBuild(dir) {
  return checkSearchFiles(async path => {
    const file = path === "/" ? "index.html" : path.includes(".") ? path.slice(1) : path.slice(1) + ".html";
    return readFile(join(dir, file), file.endsWith(".png") ? null : "utf8");
  }, true);
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const base = process.argv[2];
  if (!base) await checkBuild("dist");
  else {
    async function get(path, status = 200) {
      const res = await fetch(new URL(path, base), { redirect: "manual", signal: AbortSignal.timeout(15000) });
      assert.equal(res.status, status, path + " returned HTTP " + res.status);
      return res;
    }
    await checkSearchFiles(async path => {
      const res = await get(path);
      if (new URL(base).origin === origin) {
        const directive = res.headers.get("x-robots-tag") || "";
        if (["/account", "/profile", "/owner"].includes(path)) assert.match(directive, /noindex/);
        else assert.doesNotMatch(directive, /noindex/, path);
      }
      const type = res.headers.get("content-type");
      if (path === "/toksnip-share.png") {
        assert.match(type, /image\/png/);
        return Buffer.from(await res.arrayBuffer());
      }
      assert.match(type, path === "/measurements.json" ? /json/ : path === "/sitemap.xml" ? /xml/ : path.endsWith(".txt") ? /text\/plain/ : path.endsWith(".md") ? /text\/(markdown|plain)/ : /text\/html/);
      return res.text();
    });
    await get("/missing-toksnip-route", 404);
    const sample = await get("/compress?example=logs");
    assert.ok((await sample.text()).includes('rel="canonical" href="' + origin + '/compress"'));
    console.log("Verified HTTP status, content types and example URL canonicalization.");
  }
}
