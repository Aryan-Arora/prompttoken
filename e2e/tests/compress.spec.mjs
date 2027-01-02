// Compressing and counting without an account, in the browser and against the real engine.
import { expect, test } from "./helpers.mjs";

const results = (page) => page.getByRole("region", { name: "Compression results" });

test("the sample log gets shorter and keeps its warning and error", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.goto("/compress");
  await page.getByRole("button", { name: "Compress prompt" }).click();
  await expect(results(page)).toContainText(/[\d,]+ → [\d,]+ tokens, [\d.]+% shorter/);
  const output = results(page).locator("pre");
  await expect(output).toContainText("2384ms");
  await expect(output).toContainText("502 upstream timeout");
  await results(page).getByRole("button", { name: "Copy text" }).click();
  await expect(results(page).getByRole("button", { name: "Copied" })).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(await output.textContent());
});

test("a document with a question keeps the answer", async ({ page }) => {
  await page.goto("/compress?example=document");
  await page.getByRole("button", { name: "Compress prompt" }).click();
  await expect(results(page)).toContainText("% shorter");
  await expect(results(page).locator("pre")).toContainText("allowance of 300 euros");
  await expect(results(page).locator("pre")).toContainText("How much is the home office allowance");
});

test("text the person protects comes back unchanged", async ({ page }) => {
  await page.goto("/compress");
  const editor = page.getByRole("textbox", { name: "Original text" });
  const locked = "in order to  keep this";
  await editor.fill(`🙂 Please kindly basically summarize the report in order to save time. Quote ${locked} exactly.`);
  await editor.evaluate((element, phrase) => {
    const start = element.value.indexOf(phrase);
    element.focus();
    element.setSelectionRange(start, start + phrase.length);
  }, locked);
  await page.keyboard.press("Shift"); // the page reads the selection when a key or the mouse is released
  await page.getByRole("button", { name: /^Protect/ }).click();
  await page.getByRole("button", { name: "Compress prompt" }).click();
  await expect(results(page)).toContainText("Everything you protected is intact.");
  await expect(results(page)).toContainText("% shorter");
  expect(await results(page).locator("pre").textContent()).toContain(locked);
});

test("the home page compresses a visitor's own text", async ({ page }) => {
  await page.goto("/");
  const play = page.getByRole("region", { name: "Compression playground" });
  await play.getByRole("button", { name: "Your text", exact: true }).click();
  await play.getByRole("textbox", { name: "Text to compress" }).fill("Please kindly summarize the quarterly report in order to save everyone time. Thank you in advance.");
  await play.getByRole("button", { name: "Compress", exact: true }).click();
  await expect(play).toContainText(/\d+ to \d+ tokens/);
});

test("Analyze counts tokens and lists findings", async ({ page }) => {
  await page.goto("/analyze");
  await page.getByRole("textbox", { name: "Prompt" }).fill("Please kindly explain the delay in order to save time.");
  await page.locator("button[type=submit]", { hasText: "Analyze" }).click();
  const analysis = page.getByRole("region", { name: "Analysis results" });
  await expect(analysis).toBeVisible();
  await expect(analysis.getByLabel("Tokenized prompt")).toContainText("explain");
  await expect(page.getByRole("region", { name: "Prompt lint" })).toContainText(/\d+ findings?/);
});

for (const [status, message] of [[429, "Too many requests"], [504, "This took too long"], [500, "Request failed (500)"]]) {
  test(`a ${status} from the server is explained and the text stays`, async ({ page }) => {
    await page.route("**/api/compress", (route) => route.fulfill({ status, body: "{}" }));
    await page.goto("/compress");
    await page.getByRole("textbox", { name: "Original text" }).fill("Keep my words.");
    await page.getByRole("button", { name: "Compress prompt" }).click();
    await expect(page.getByRole("alert")).toContainText(message);
    await expect(page.getByRole("textbox", { name: "Original text" })).toHaveValue("Keep my words.");
    await expect(page.getByRole("button", { name: "Compress prompt" })).toBeEnabled();
  });
}
