// Every public address opens, by the same routing rules as the live site.
import { readFileSync } from "node:fs";
import { pages } from "../../frontend/src/search.js";
import { expect, test } from "./helpers.mjs";

const source = readFileSync(new URL("../../frontend/src/App.jsx", import.meta.url), "utf8");
const routed = [...source.matchAll(/path: "(\/[^"]*)"/g)].map(([, path]) => path);
const desktopOnly = ["/activity", "/plan", "/settings", "/404"];
const all = [...new Set([...Object.keys(pages), ...routed])].filter((path) => !desktopOnly.includes(path));

test("the list of pages was found", () => {
  expect(all.length).toBeGreaterThan(25);
  expect(all).toEqual(expect.arrayContaining(["/", "/compress", "/account", "/profile", "/owner", "/privacy"]));
});

for (const path of all) {
  test(`${path} opens`, async ({ page }) => {
    const response = await page.goto(path);
    expect(response.status(), "an address missing from vercel.json is a 404").toBe(200);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Page not found" })).toHaveCount(0);
    await expect(page.getByText("Loading workspace…")).toHaveCount(0);
    await page.waitForLoadState("networkidle");
    await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1); // still there once React has taken over
  });
}

test("addresses that do not exist say so", async ({ page }) => {
  const response = await page.goto("/no-such-page");
  expect(response.status()).toBe(404);
  await expect(page.getByRole("heading", { name: "Page not found" })).toBeVisible();
});

test("old and alternative addresses lead to the right page", async ({ page }) => {
  for (const [from, to] of [["/pricing", "/#pricing"], ["/benchmark", "/benchmarks"], ["/compress.html", "/compress"],
    ["/mcp/", "/mcp"], ["/index.html", "/"]]) {
    await page.goto(from);
    const { pathname, hash } = new URL(page.url());
    expect(pathname + hash, from).toBe(to);
  }
});

test("the menu moves between pages without a reload", async ({ page }) => {
  await page.goto("/");
  await page.evaluate(() => { window.sameDocument = true; });
  const menu = page.getByRole("navigation", { name: "Main navigation" });
  for (const [link, heading] of [["Analyze", /./], ["Compress", "Compress prompts and logs"], ["MCP", /./]]) {
    await menu.getByRole("link", { name: link, exact: true }).click();
    await expect(page).toHaveURL(new RegExp(`/${link.toLowerCase()}$`));
    await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
  }
  await page.goBack();
  await expect(page.getByRole("heading", { level: 1, name: "Compress prompts and logs" })).toBeVisible();
  expect(await page.evaluate(() => window.sameDocument)).toBe(true);
});

test.describe("on a phone", () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true });
  for (const path of ["/", "/compress", "/analyze", "/account", "/mcp"]) {
    test(`${path} fits the screen`, async ({ page }) => {
      await page.goto(path);
      await page.waitForLoadState("networkidle");
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
    });
  }

  test("the menu opens and leads to the editor", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: "Open navigation" }).click();
    await page.getByRole("navigation", { name: "Main navigation" }).getByRole("link", { name: "Compress", exact: true }).click();
    await expect(page.getByRole("heading", { level: 1, name: "Compress prompts and logs" })).toBeVisible();
  });
});
