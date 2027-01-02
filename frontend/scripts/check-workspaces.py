"""Optional browser checks with Python Playwright and Chrome.

Run python3 scripts/check-workspaces.py from frontend with Vite on port 5173
and the local API on 8000, or serve the production build with /api on 5173.
Only synthetic input goes to the local servers. No account is required.
"""
from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:5173"
LOCAL = (BASE + "/", "http://localhost:8000/", "http://127.0.0.1:8000/")


def local_only(route):
    if route.request.url.startswith(LOCAL):
        route.continue_()
    else:
        # Use a signed-out session even when the build has a hosted auth URL.
        route.fulfill(body="null", content_type="application/json", headers={
            "Access-Control-Allow-Origin": BASE, "Access-Control-Allow-Credentials": "true",
            "Access-Control-Allow-Headers": "content-type, authorization, x-requested-with",
        })


def check_intro(browser):
    # Hold back the initial route so the test is independent of network speed.
    page = browser.new_page(reduced_motion="no-preference", viewport={"width": 390, "height": 844})
    page.route("**/*", local_only)
    page.add_init_script("""document.addEventListener("toksnip:ready", event => {
        event.stopImmediatePropagation();
        window.releaseIntro = () => document.dispatchEvent(new Event("toksnip:ready"));
    }, { capture: true, once: true })""")
    page.goto(BASE + "/")
    page.wait_for_function("typeof window.releaseIntro === 'function'")
    intro = page.locator("#ts-intro")
    expect(intro).to_be_visible()
    expect(intro.locator(".ts-mark")).to_have_css("opacity", "0")
    page.evaluate("window.releaseIntro()")
    expect(intro).to_have_count(0)
    page.locator(".site-menu-toggle").click()
    page.locator('.site-nav a[href="/analyze"]').click()
    expect(page.locator("#an-prompt")).to_be_editable()
    expect(intro).to_have_count(0)
    page.reload()
    page.keyboard.press("Escape")
    expect(intro).to_have_count(0)
    page.close()


def check_home_motion(page):
    page.goto(BASE + "/")
    expect(page.locator("#ts-intro")).to_have_count(0)
    art = page.locator(".fold-art")
    expect(art).to_be_visible()
    # The server-rendered page and the reduced-motion UI both show the
    # finished chart. Wait for hydration before testing the pointer response.
    expect(page.locator(".evidence-strip").first).to_have_attribute("data-motion", "instant")
    running = "e => e.getAnimations({subtree: true}).some(a => a.playState === 'running')"
    expect(art).to_have_css("pointer-events", "none")
    assert not art.evaluate(running)
    page.emulate_media(reduced_motion="no-preference")
    art.click()
    assert art.locator(".liquid-wave").evaluate(running)
    page.emulate_media(reduced_motion="reduce")
    page.wait_for_function("""() => !document.querySelector('.fold-art')
        .getAnimations({subtree:true}).some(a => a.playState === 'running')""")
    prompt = page.locator(".play-tabs button").filter(has_text="Prompt")
    prompt.focus()
    page.keyboard.press("Enter")
    expect(prompt).to_have_attribute("aria-pressed", "true")
    assert not prompt.evaluate(running)


def check_prerendered_editors(browser):
    # Vite dev serves an empty shell. In a production build the fields are
    # visible before scripts load but cannot yet preserve input or submit.
    static = browser.new_page(java_script_enabled=False)
    static.route("**/*", local_only)
    for path, field, form in [("/analyze", "#an-prompt", ".an-workbench"),
                              ("/compress", "#compress-prompt", ".cp-form")]:
        static.goto(BASE + path)
        if static.locator("#root > *").count():
            expect(static.locator(field)).to_have_attribute("readonly", "")
            expect(static.locator(form + " [type=submit]")).to_be_disabled()
    static.close()


def check_analyze(page):
    page.goto(BASE + "/analyze")
    page.locator("#an-prompt").fill("Please explain <|endoftext|> 👩🏽‍💻.")
    page.locator(".an-workbench [type=submit]").click()
    viewer = page.locator(".an-token-map")
    expect(viewer).to_contain_text("<|endoftext|>", timeout=30000)
    expect(viewer).not_to_contain_text("�")
    expect(viewer.locator('[title^="Tokens "]').first).to_be_visible()
    page.locator(".an-clear").click()
    expect(viewer).to_have_count(0)


def check_protection(page):
    page.goto(BASE + "/compress")
    prompt = page.locator("#compress-prompt")
    phrase = "in order to  help"
    prompt.fill(f"🌍 Please summarize this {phrase} everyone.")
    prompt.evaluate("""(e, phrase) => {
        e.focus();
        const start = e.value.indexOf(phrase);
        e.setSelectionRange(start, start + phrase.length);
        e.dispatchEvent(new PointerEvent("pointerup", {bubbles: true}));
    }""", phrase)
    page.get_by_role("button", name="Protect selection").click()
    page.locator('header a[href="/analyze"]').click()
    expect(page.locator("#an-prompt")).to_be_visible()
    page.locator('header a[href="/compress"]').click()
    expect(page.locator(".cp-locks li")).to_have_count(1)
    page.locator("#compress-method").select_option("rules")
    with page.expect_response("**/compress") as response:
        page.locator(".cp-actions [type=submit]").click()
    result = response.value.json()
    assert result["protected"] == {"total": 1, "intact": 1}
    assert phrase in result["compressed"]
    page.locator('header a[href="/analyze"]').click()
    page.locator("#an-prompt").fill("Different text.")
    page.locator('header a[href="/compress"]').click()
    expect(prompt).to_have_value("Different text.")
    expect(page.locator(".cp-locks li")).to_have_count(0)


def check_file_switch(page):
    page.goto(BASE + "/compress?example=logs")
    page.locator(".cp-examples button").first.click()
    page.wait_for_url(BASE + "/compress?example=prompt")
    # Pause the browser's file read to reproduce a slow upload deterministically.
    page.evaluate("""() => {
        const read = File.prototype.text;
        File.prototype.text = async function () {
            await new Promise(resolve => {window.finishRead = resolve});
            return read.call(this);
        };
    }""")
    page.locator("input[type=file]").set_input_files({
        "name": "test.log", "mimeType": "text/plain", "buffer": b"INFO ready",
    })
    page.wait_for_function("typeof window.finishRead === 'function'")
    expect(page.locator(".cp-actions [type=submit]")).to_be_disabled()
    page.evaluate("window.finishRead()")
    expect(page.locator("#compress-prompt")).to_have_value("INFO ready")
    expect(page).to_have_url(BASE + "/compress")


if __name__ == "__main__":
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        page = browser.new_page(reduced_motion="reduce")
        page.route("**/*", local_only)
        check_intro(browser)
        check_home_motion(page)
        check_prerendered_editors(browser)
        check_analyze(page)
        check_protection(page)
        check_file_switch(page)
        browser.close()
        print("Workspace checks passed.")
