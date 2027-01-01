import { checkBuild } from "./check-seo.mjs";
import { build } from "vite";
import { readFile, writeFile, mkdtemp, rm, copyFile } from "node:fs/promises";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

export async function prerenderSite(config) {
  const out = resolve(config.root, config.build.outDir);
  const temp = await mkdtemp(join(config.root, "node_modules/.toksnip-ssr-"));
  try {
    await build({
      mode: config.mode, logLevel: "error",
      build: { ssr: "scripts/render.jsx", outDir: temp, copyPublicDir: false, manifest: false },
    });
    const { GUIDE_DATES, pages, origin, render } = await import(pathToFileURL(join(temp, "render.js")));
    const template = await readFile(join(out, "index.html"), "utf8");
    const manifest = JSON.parse(await readFile(join(out, ".vite/manifest.json"), "utf8"));
    const paths = Object.keys(pages);
    for (const path of [...paths, "/account", "/profile", "/owner", "/404"]) {
      const { head, body } = await render(path);
      const css = routeStyles(manifest, path);
      const page = template.replace("<!-- route-head -->", () => head)
        .replace("</head>", () => css + "</head>")
        .replace('<div id="root"></div>', () => body);
      const filename = path === "/" ? "index.html" : path.slice(1) + ".html";
      await writeFile(join(out, filename), page);
    }
    const urls = paths.map(path => "  <url><loc>" + origin + path + "</loc>" + (GUIDE_DATES[path] ? "<lastmod>" + GUIDE_DATES[path] + "</lastmod>" : "") + "</url>").join("\n");
    await writeFile(join(out, "sitemap.xml"),
      '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "\n</urlset>\n");
    await copyFile(join(config.root, "src/measurements.json"), join(out, "measurements.json"));
    await checkBuild(out);
    console.log("Prerendered " + paths.length + " public pages, account shell and 404.");
  } finally {
    await rm(temp, { recursive: true, force: true });
  }
}

// Style the initial route before lazy JS arrives. Follow shared Vite chunks too.
function routeStyles(manifest, path) {
  const routes = {
    "/": [], "/account": ["Account"], "/profile": ["Profile"], "/owner": ["Owner"], "/404": [],
    "/analyze": ["Analyze", "WorkspaceGuide"], "/compress": ["Compress", "WorkspaceGuide"],
    "/benchmarks": ["Benchmark"],
  };
  const css = new Set();
  const seen = new Set();
  function visit(key) {
    if (seen.has(key)) return;
    seen.add(key);
    const chunk = manifest[key];
    if (!chunk) throw new Error("Unknown CSS entry " + key);
    for (const shared of chunk.imports || []) visit(shared);
    for (const file of chunk.css || []) css.add(file);
  }
  for (const name of [...(routes[path] ?? ["InfoPages"]), "Feedback"]) visit("src/" + name + ".jsx");
  for (const file of manifest["index.html"].css || []) css.delete(file);
  return [...css].map(file => '<link rel="stylesheet" href="/' + file + '">').join("");
}
