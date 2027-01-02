"""Session isolation regression. Run like check-workspaces.py with auth configured.

Only synthetic sessions are used. All auth and account traffic is intercepted.
"""
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:5173"
PRIVATE = "Synthetic signed-in test draft"
SESSION = {
    "user": {"id": "demo", "name": "Example", "email": "demo@example.test"},
    "session": {"token": "fixture", "userId": "demo", "expiresAt": "2035-01-01T00:00:00Z"},
}


def check(browser):
    context = browser.new_context(reduced_motion="reduce")
    reject = True
    context.set_default_timeout(7000)
    errors = []

    def fixture(route):
        url = route.request.url
        path = urlsplit(url).path
        if url.startswith(BASE + "/") and not path.startswith("/api/account"):
            return route.continue_()
        status, data = 200, {}
        if path.startswith("/api/account/"):
            status, data = 503, {"detail": "Fixture unavailable"}
        if path.endswith("/get-session"):
            data = SESSION
        if path.endswith("/sign-out"):
            if reject:
                status, data = 403, {"message": "Simulated network failure"}
            else:
                data = {"success": True}
        route.fulfill(status=status, json=data, headers={
            "Access-Control-Allow-Origin": BASE, "Access-Control-Allow-Credentials": "true",
            "Access-Control-Allow-Headers": "content-type, authorization, x-requested-with",
            "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        })

    context.route("**/*", fixture)
    pages = [context.new_page(), context.new_page()]
    for page in pages:
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(BASE + "/analyze")
        expect(page.locator("header .header-account")).to_be_visible()
        page.locator("#an-prompt").fill(PRIVATE)

    page = pages[0]
    page.locator('header a[href="/account"]').click()
    page.get_by_role("link", name="View profile").click()
    button = page.get_by_role("button", name="Sign out", exact=True)
    button.click()
    expect(page.get_by_text("Could not confirm sign-out.", exact=False)).to_be_visible()
    expect(button).to_be_enabled()
    reject = False
    button.click()
    for page in pages:
        expect(page.locator("header .header-account")).to_have_count(0)
        page.locator('header a[href="/compress"]').click()
        expect(page.locator("#compress-prompt")).not_to_have_value(PRIVATE)
        page.locator('header a[href="/analyze"]').click()
        expect(page.locator("#an-prompt")).not_to_have_value(PRIVATE)
    assert not errors, errors
    context.close()


if __name__ == "__main__":
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        check(browser)
        browser.close()
        print("Sign-out failure, retry and cross-tab workspace checks passed.")
