"""Exercise a seeded disposable Docker project on the documented loopback port."""
import json
import os
from pathlib import Path
from time import time_ns

from playwright.sync_api import sync_playwright

base = "http://127.0.0.1:8000"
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
            page.locator("#next-status").select_option(target)
            with page.expect_navigation():
                page.locator("form.transition-form button").click()
        page.locator("form[action$='/attest/'] button").click()
        page.get_by_text("Attested", exact=False).first.wait_for()
        context.set_offline(True)
        page.locator("#connection").wait_for(state="visible", timeout=3500)
        context.set_offline(False)
        page.wait_for_function("document.querySelector('#connection').textContent.includes('online')")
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
