"""Browser regression on the isolated, seeded loopback API."""

import os

from playwright.sync_api import expect, sync_playwright


def swagger(page):
    origin = f"http://127.0.0.1:{int(os.environ['DEMO_LOCAL_PORT'])}"

    def local_only(route):
        if route.request.url.startswith(origin + "/"):
            route.continue_()
        else:
            route.abort()

    page.route("**/*", local_only)
    page.goto(origin + "/docs")
    expect(page.locator(".opblock")).to_have_count(9)
    page.get_by_role("button", name="Authorize", exact=True).first.click()
    expect(page.locator(".auth-container")).to_contain_text("X-API-Key")
    page.get_by_role("button", name="Close", exact=True).last.click()
    page.locator(".opblock-summary").filter(has_text="/health").click()
    page.get_by_role("button", name="Try it out").click()
    page.get_by_role("button", name="Execute", exact=True).click()
    expect(page.locator(".live-responses-table")).to_contain_text('"database": "ok"')
    page.unroute("**/*", local_only)


def searches(page):
    page.goto(f"http://127.0.0.1:{int(os.environ['DEMO_LOCAL_PORT'])}/", wait_until="networkidle")
    page.get_by_text("NevisWealth", exact=True).click()
    key = page.get_by_label("API key", exact=True)
    key.fill("invalid")
    page.locator("#save").click()
    expect(page.get_by_role("alert")).to_contain_text("401")
    key.fill(os.environ["DEMO_LOCAL_KEY"])
    page.locator("#save").click()
    page.get_by_text("John Doe", exact=True).first.click()
    expect(page.locator("#detail")).to_contain_text("john.doe@neviswealth.com")
    page.get_by_text("Electricity bill March 2024", exact=True).click()
    expect(page.locator("#detail")).to_contain_text("utility bill")
    page.get_by_text("View JSON").click()
    expect(page.locator("pre")).to_contain_text("summary_source")
    page.keyboard.press("Escape")
    assert not page.evaluate("localStorage.length + sessionStorage.length")
    assert os.environ["DEMO_LOCAL_KEY"] not in page.content()


def create_sample(page):
    page.get_by_text("Generator", exact=True).click()
    identity = page.locator(".identity small")
    first = identity.inner_text()
    page.get_by_role("button", name="Shuffle").click()
    assert first != identity.inner_text()
    email = identity.inner_text()
    page.get_by_role("button", name="Create sample").click()
    expect(page.get_by_text("Delete client", exact=True)).to_be_visible()
    expect(identity).to_have_text(email)
    expect(page.locator("#detail .row")).to_have_count(2)
    page.get_by_text("Delete client", exact=True).click()
    page.get_by_text("Cancel", exact=True).click()
    expect(identity).to_have_text(email)
    page.locator("#detail .remove").click()
    page.locator("#save").click()
    expect(page.locator("#activity")).to_contain_text("204")


def manual(page):
    page.locator("#new").click()
    page.get_by_label("First name").fill("Nora")
    page.get_by_label("Last name").fill("Reed")
    email = page.get_by_label("Email", exact=True)
    email.fill("john.doe@neviswealth.com")
    page.locator("#save").click()
    expect(page.get_by_role("alert")).to_contain_text("409")
    email.fill("nora.reed@example.org")
    page.locator("#save").click()
    page.get_by_text("Add document", exact=True).click()
    page.get_by_label("Title", exact=True).fill("Nora receipt")
    page.get_by_label("Content", exact=True).fill("Paid EUR 90. <b>Plain text</b>")
    page.locator("#save").click()
    expect(page.locator(".content")).to_contain_text("<b>Plain text</b>")
    page.locator("#detail .remove").click()
    page.locator("#save").click()
    expect(page.locator("#detail")).to_contain_text("No documents yet")
    page.locator("#detail .remove").click()
    page.locator("#save").click()
    expect(page.locator("#activity")).to_contain_text("204")


def edge_cases(page):
    query = page.locator("#query")
    query.fill("   ")
    query.press("Enter")
    expect(page.locator("#notice")).to_contain_text("422")
    query.fill("quantum chromodynamics")
    query.press("Enter")
    expect(page.locator("#results")).to_contain_text("No matches")
    # Six hits for `income` (five documents and Jane Doe's description) page past the limit of 5.
    query.fill("income")
    query.press("Enter")
    page.get_by_text("Next", exact=True).click()
    expect(page.locator("#results")).to_contain_text("Page 2")
    page.get_by_text("Previous", exact=True).click()
    expect(page.locator("#results")).to_contain_text("Page 1")
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    page.locator("#access").click()
    expect(page.locator("#access")).to_have_text("Connect")
    expect(page.locator("#inspect")).to_be_hidden()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 850})
        page.set_default_timeout(8000)
        errors = []
        page.on("pageerror", lambda e: errors.append(e.name))
        swagger(page)
        searches(page)
        create_sample(page)
        manual(page)
        edge_cases(page)
        browser.close()
        assert not errors, errors
        print("Browser checks passed on desktop and mobile layouts.")
