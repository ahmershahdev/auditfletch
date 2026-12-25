"""Exercise a seeded disposable Docker project on the documented loopback port."""
import json
import os
from pathlib import Path
from time import time_ns

from playwright.sync_api import expect, sync_playwright

base = f"http://127.0.0.1:{int(os.environ.get('QUALIFICATION_PORT', '8000'))}"
runtime = Path(__file__).resolve().parents[1] / "runtime"


def verify(engine, width, email, password):
    browser = engine.launch()
    print(engine.name, width, "started", flush=True)
    context = browser.new_context(base_url=base, viewport={"width": width, "height": 860})
    page = context.new_page()
    page.set_default_timeout(12000)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("response", lambda response: errors.append(response.status) if response.status >= 500 else None)
    try:
        page.goto("/account/login/")
        page.locator("input[name=username]").fill(email)
        page.locator("input[name=password]").fill(password)
        page.locator("form button[type=submit]").last.click()
        page.wait_for_url("**/workspace/")
        page.screenshot(path=runtime / f"{engine.name}-{width}-overview.png")
        for route in ("settings", "reports", "team", "controls/new", "audits/new", "exceptions/new"):
            response = page.goto(f"/workspace/{route}/")
            print(route, response.status, flush=True)
            assert response.ok, (route, response.status)
            page.locator("main h1").wait_for()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), route
            if route == "settings":
                labels = page.locator(".checkbox-field label")
                assert labels.count() == 2
                for label in labels.all():
                    assert label.bounding_box()["width"] >= min(205, width / 2)
                page.locator("#id_independent_review").focus()
                page.keyboard.press("Space")
                assert page.locator("#id_independent_review").is_checked()
            if route in {"reports", "settings", "team"}:
                page.screenshot(path=runtime / f"{engine.name}-{width}-{route}.png", full_page=True)
        page.goto("/workspace/controls/new/")
        title = f"Review {engine.name} {time_ns()}"
        page.locator("input[name=title]").fill(title)
        page.locator("form.record-form button[type=submit]").click()
        page.locator("#next-status").wait_for()
        for target in ("active", "review", "approved"):
            form = page.locator("form.transition-form")
            # The native select exposes the same role until the enhanced trigger takes over.
            choice = form.locator('button[role="combobox"]')
            choice.focus()
            expect(choice).to_be_focused()
            page.keyboard.press("Enter")
            expect(choice).to_have_attribute("aria-expanded", "true")
            label = form.locator(f'#next-status option[value="{target}"]').text_content()
            choice.press("Home")
            for _ in range(form.get_by_role("option").count()):
                active = choice.get_attribute("aria-activedescendant")
                assert active, (engine.name, width, target)
                if page.locator(f"#{active}").inner_text() == label:
                    break
                choice.press("ArrowDown")
            choice.press("Enter")
            assert form.locator("#next-status").input_value() == target
            version = form.locator('input[name="version"]')
            current = int(version.input_value())
            with page.expect_response(lambda response: response.request.method == "POST") as sent:
                form.locator("button[type=submit]").click()
            assert sent.value.status == 302, (engine.name, width, target, sent.value.status)
            # A redirect to this same URL can leave the previous document in the load state.
            expect(version).to_have_value(str(current + 1))
        page.locator("form[action$='/attest/'] button").click()
        page.get_by_text("Attested", exact=False).first.wait_for()
        page.goto("/workspace/controls/new/")
        draft = page.locator("input[name=title]")
        draft.fill("Pending local change")
        context.set_offline(True)
        page.locator("#connection").wait_for(state="visible", timeout=3500)
        context.set_offline(False)
        page.wait_for_function("document.querySelector('#connection').textContent.includes('online')")
        assert draft.input_value() == "Pending local change"
        assert not errors, errors
        print(json.dumps({"engine": engine.name, "width": width, "result": "pass"}), flush=True)
    finally:
        browser.close()


if __name__ == "__main__":
    account = (runtime / "qual-test-account.txt").read_text(encoding="utf-8")
    email, password = [line.split(": ", 1)[1] for line in account.splitlines() if ": " in line][:2]
    with sync_playwright() as runner:
        for name in os.getenv("BROWSERS", "chromium,firefox,webkit").split(","):
            for width in (1440, 390):
                verify(getattr(runner, name), width, email, password)
