// The page shows its editor before its scripts arrive. Text put in during that moment used to be
// replaced by the sample, which was then what got compressed.
import { expect, test } from "./helpers.mjs";

for (const [path, editorName, button] of [
  ["/compress", "Original text", "Compress prompt"],
  ["/compress?example=document", "Original text", "Compress prompt"],
  ["/analyze", "Prompt", "Analyze"],
]) {
  test(`${path} takes text only once it can keep it`, async ({ page }) => {
    let release;
    const scripts = new Promise((resolve) => { release = resolve; });
    await page.route("**/assets/*.js", async (route) => { await scripts; await route.continue(); });
    const opened = page.goto(path);
    const editor = page.getByRole("textbox", { name: editorName });
    const submit = page.locator("button[type=submit]", { hasText: button });
    await expect(editor).toBeVisible();
    await expect(editor).not.toBeEditable();
    await expect(submit).toBeDisabled();

    const pasted = editor.fill("My own words, pasted early."); // goes in at the first moment the editor allows it
    release();
    await pasted;
    await opened;
    await page.waitForLoadState("networkidle");
    await expect(editor).toHaveValue("My own words, pasted early.");
    await expect(submit).toBeEnabled();
  });
}
