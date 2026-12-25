"""Run the console script in isolated Chromium documents, without submitting account data."""

import subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright


SCRIPT = Path(__file__).resolve().parents[1] / "static/js/app.js"


def instrument(path):
    return subprocess.check_output(
        ["node", "-e", """
            const {createInstrumenter} = require('istanbul-lib-instrument');
            const file = process.argv[1];
            const source = require('node:fs').readFileSync(file, 'utf8');
            process.stdout.write(createInstrumenter().instrumentSync(source, file));
        """, path],
        cwd=SCRIPT.parents[2], text=True, encoding="utf-8",
    )


SEARCH = instrument("static/js/record-search.js")
SOURCE = instrument("static/js/app.js")
CHOICES = instrument("static/js/choices.js")


def check_forms(page):
    page.set_content("""
        <div id="connection" hidden></div>
        <form method="post" target="output" action="about:blank">
          <input type="password" name="password1">
          <input type="password" name="password2">
          <div data-captcha-mode="v3" data-captcha-action="signup">
            <input type="hidden" name="g-recaptcha-response">
            <span class="captcha-error"></span>
          </div>
          <button type="submit">Register</button>
        </form>
        <iframe name="output"></iframe>
        <form method="get" target="output" action="about:blank"></form>
    """)
    page.add_script_tag(content=SOURCE)
    password = page.locator("input[name=password1]")
    for value, status in (("", "Enter a password"), ("short", "Too short"),
                          ("sample text here!", "Fair"), ("Synthetic-Test-123", "Strong")):
        password.fill(value)
        assert page.locator(".strength-state").inner_text() == status
    toggle = page.locator(".password-toggle").first
    for field_type in ("text", "password"):
        toggle.click()
        assert password.get_attribute("type") == field_type

    page.evaluate("""() => {
        window.postCount = 0;
        document.addEventListener("submit", event => {
            if (event.target.method === "post" && !event.defaultPrevented) window.postCount++;
        });
        document.forms[1].requestSubmit();
    }""")
    form = page.locator("form").first
    submit = form.locator("button[type=submit]")
    submit.click()
    assert page.locator(".captcha-error").inner_text()
    assert submit.is_enabled() and form.get_attribute("aria-busy") is None

    page.clock.install()
    # Simulate only the provider callback lifecycle in an isolated document.
    page.evaluate("""() => {
        window.grecaptcha = {
            ready: callback => callback(),
            execute: () => new Promise((resolve, reject) => {
                window.completeCheck = resolve;
                window.failCheck = reject;
            })
        };
        document.forms[0].requestSubmit();
        document.forms[0].requestSubmit();
    }""")
    assert submit.is_disabled()
    page.clock.fast_forward(13000)
    assert submit.is_enabled()
    page.evaluate("""() => {
        const oldReady = window.grecaptcha.ready;
        window.grecaptcha.ready = callback => { window.lateCallback = callback; };
        document.forms[0].requestSubmit();
        window.grecaptcha.ready = oldReady;
    }""")
    page.clock.fast_forward(13000)
    page.evaluate("window.lateCallback()")
    assert submit.is_enabled()
    page.evaluate("window.completeCheck('stale')")
    assert page.evaluate("window.postCount") == 0
    submit.click()
    page.clock.fast_forward(13000)
    page.evaluate("window.failCheck()")
    submit.click()
    page.evaluate("window.failCheck()")
    assert submit.is_enabled() and form.get_attribute("aria-busy") is None
    submit.click()
    page.evaluate("window.completeCheck('fixture')")
    page.wait_for_function("window.postCount === 1")
    assert form.get_attribute("aria-busy") == "true"
    page.evaluate("window.dispatchEvent(new Event('pageshow'))")
    assert form.get_attribute("aria-busy") is None



def check_connection(page):
    page.set_content("""
        <div id="connection" hidden></div>
        <form method="post" action="about:blank" target="output"></form>
        <iframe name="output"></iframe>
    """)
    page.add_script_tag(content=SOURCE)
    page.context.set_offline(True)
    page.locator("#connection").wait_for(state="visible")
    page.evaluate("document.forms[0].requestSubmit()")
    assert page.locator("form").get_attribute("aria-busy") is None
    page.context.set_offline(False)
    page.wait_for_function("document.querySelector('#connection').textContent.includes('online')")
    assert page.evaluate("""() => {
        const target = document.forms[0];
        target.requestSubmit();
        const duplicate = new SubmitEvent('submit', {bubbles: true, cancelable: true});
        return !target.dispatchEvent(duplicate);
    }""")


def check_navigation(page):
    page.set_content("""
        <button class="menu-button">Menu</button>
        <aside class="sidebar"><a href="#local">Workspace</a></aside>
        <button data-theme-toggle><span class="sky-disc"></span></button>
        <button class="public-menu-button">Navigation</button>
        <nav class="public-nav">
          <details class="nav-dropdown"><summary>Product</summary><a href="#local">View</a></details>
          <details class="nav-dropdown"><summary>Help</summary></details>
        </nav>
        <a href="#top" style="position:fixed;bottom:12px;right:12px" hidden class="return-top">Top</a>

        <div class="sample">
          <div class="sample-filters" hidden><button data-check="one">One</button><button data-check="all">All</button></div>
          <div data-kind="one">Example</div><div data-kind="two">Another</div>
        </div>
    """)
    page.evaluate("""Object.defineProperty(window, 'localStorage', {
        value: {setItem: (key, mode) => { window.choice = mode; }}
    })""")
    page.add_script_tag(content=SOURCE)
    switch = page.locator("[data-theme-toggle]")
    assert switch.get_attribute("aria-checked") == "false"
    switch.click()
    page.wait_for_selector('html[data-theme="dark"]')
    assert switch.get_attribute("aria-checked") == "true"
    assert page.evaluate("window.choice") == "dark"
    page.emulate_media(reduced_motion="reduce")
    switch.press("Space")
    assert page.locator("html").get_attribute("data-theme") == "light"
    assert switch.get_attribute("aria-checked") == "false"
    assert page.evaluate("window.choice") == "light"

    def swipe(x, y, fingers=1):
        switch.evaluate("""(button, [x, y, fingers]) => {
            const start = new Touch({identifier: 0, target: button, clientX: 80, clientY: 80});
            const end = new Touch({identifier: 0, target: button, clientX: 80+x, clientY: 80+y});
            button.dispatchEvent(new TouchEvent("touchstart", {touches: Array(fingers).fill(start)}));
            button.dispatchEvent(new TouchEvent("touchend", {changedTouches: [end], cancelable: true}));
        }""", [x, y, fingers])

    swipe(10, 0)
    swipe(22, 39)
    swipe(38, 5, fingers=2)
    assert switch.get_attribute("aria-checked") == "false"
    swipe(40, 4)
    assert switch.get_attribute("aria-checked") == "true"
    swipe(0, 0)
    assert switch.get_attribute("aria-checked") == "false"
    page.emulate_media(reduced_motion="no-preference")
    menu = page.locator(".menu-button")
    menu.click()
    assert page.locator(".sidebar a").evaluate("link => link === document.activeElement")
    page.keyboard.press("Escape")
    assert menu.get_attribute("aria-expanded") == "false"
    menu.click()
    menu.click()
    page.keyboard.press("Tab")
    public = page.locator(".public-menu-button")
    public.click()
    page.locator("summary").first.click()
    page.locator("summary").first.click()
    page.locator("summary").first.click()
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    assert public.get_attribute("aria-expanded") == "false"
    public.click()
    public.click()
    public.click()
    page.locator("summary").first.click()
    page.locator("summary").last.focus()
    page.locator("body").evaluate("node => node.click()")
    assert public.evaluate("node => node === document.activeElement")
    page.locator("[data-check=one]").click()
    assert page.locator("[data-kind=two]").is_hidden()
    page.locator("[data-check=all]").click()
    assert page.locator("[data-kind=two]").is_visible()
    page.evaluate("""() => {
        document.documentElement.id = 'top';
        document.body.style.height = '1800px';
        window.scrollTo(0, 0);
    }""")
    top = page.locator(".return-top")
    assert top.is_hidden()
    page.evaluate("window.scrollTo(0, 800)")
    top.wait_for(state="visible")
    page.evaluate("""() => {
        const tracker = document.querySelector('.return-top');
        tracker.addEventListener("click", event => event.preventDefault(), {once: true});
        tracker.click();
    }""")
    page.wait_for_selector(".return-top.climbing")
    page.wait_for_selector(".return-top:not(.climbing)")
    assert top.is_visible()
    page.evaluate("""() => {
        const link = document.querySelector('.return-top');
        link.addEventListener('click', e => e.preventDefault(), {once: true});
        link.click();
        window.scrollTo(0, 650);
    }""")
    page.wait_for_function("scrollY === 650")
    page.evaluate("document.querySelector('.return-top').click()")
    top.wait_for(state="hidden")
    page.wait_for_function("window.scrollY === 0")


def check_preferences(page):
    page.set_content("""
        <button data-theme-toggle><span class="sky-disc"></span></button>
        <form target="output" method="post" action="about:blank">
          <div data-captcha-mode="v3">
            <span class="captcha-error"></span>
            <input type="hidden" name="g-recaptcha-response">
          </div>
        </form>
        <iframe name="output"></iframe>
        <a class="return-top" style="position:fixed;bottom:16px" hidden href="#top">Top</a>
    """)
    page.evaluate("""() => {
        Object.defineProperty(window, 'localStorage', {value: {getItem: () => 'obsolete'}});
        document.documentElement.id = 'top';
        document.body.style.height = '2100px';
    }""")
    page.add_script_tag(content=SOURCE)
    assert page.locator("html").get_attribute("data-theme") == "light"
    page.evaluate("document.forms[0].requestSubmit()")
    assert page.locator(".captcha-error").inner_text()
    page.evaluate("""() => {
        window.grecaptcha = {ready: cb => cb(), execute: () => Promise.resolve("fixture")};
        document.forms[0].requestSubmit();
    }""")
    assert page.locator('input[type=hidden]').input_value() == "fixture"
    page.evaluate("""() => {
        const link = document.querySelector('.return-top');
        link.addEventListener('click', event => event.preventDefault());
        link.dispatchEvent(new MouseEvent("click", {ctrlKey: true, cancelable: true}));
        link.click();
    }""")
    page.emulate_media(reduced_motion="reduce")
    page.evaluate("scrollTo(0, 850)")
    page.locator(".return-top").wait_for(state="visible")
    page.evaluate("document.querySelector('.return-top').click()")
    assert not page.locator(".climbing").count()


def check_workflow(page):
    page.set_content("""
        <div class="review-tour">
          <div class="review-stages"><a href="#first">Assign</a><a href="#last">Verify</a></div>
          <div class="review-desk">
            <article id="first"><h3>Owner</h3></article>
            <article id="last"><h3>Closed</h3></article>
          </div>
          <div class="review-controls" hidden>
            <span role="status"></span><button>Previous</button><button>Next</button>
          </div>
        </div>
    """)
    page.add_script_tag(content=SOURCE)
    first, last = page.get_by_role("tab").all()
    assert first.get_attribute("aria-selected") == "true"
    first.focus()
    for key, expected in [("End", last), ("ArrowRight", first), ("ArrowLeft", last), ("Home", first)]:
        page.keyboard.press(key)
        assert expected.evaluate("element => element === document.activeElement")
        assert expected.get_attribute("aria-selected") == "true"
    page.keyboard.press("Tab")
    first.focus()
    page.keyboard.press("Space")
    last.click()
    assert page.get_by_role("tabpanel").inner_text() == "Closed"
    page.get_by_text("Previous", exact=True).click()
    assert page.get_by_role("tabpanel").inner_text() == "Owner"
    page.get_by_text("Next", exact=True).click()
    assert page.get_by_role("status").inner_text() == "Step 2 of 2"
    desk = page.locator(".review-desk")
    desk.hover()
    assert page.locator(".review-tour").evaluate("t => t.style.getPropertyValue('--turn')")
    page.mouse.move(1, 1)
    assert not page.locator(".review-tour").evaluate("t => t.style.getPropertyValue('--turn')")
    page.emulate_media(reduced_motion="reduce")
    desk.hover()
    assert not page.locator(".review-tour").evaluate("t => t.style.getPropertyValue('--turn')")


def check_recovery(page):
    page.clock.install()
    page.context.set_offline(True)
    page.set_content("""
        <div id="connection" hidden></div>
        <form method="post" target="output" action="about:blank"></form>
        <iframe name="output"></iframe>
        <button data-theme-toggle><span class="sky-disc"></span></button>
        <div><div data-captcha-widget style="width: 280px"></div><span class="captcha-error"></span></div>
        <div><div data-captcha-widget style="width: 340px"></div><span class="captcha-error"></span></div>
        <form><div data-captcha-mode="v3"></div></form>
    """)
    page.evaluate("""() => {
        document.documentElement.dataset.theme = "dark";
        Object.defineProperty(document, "startViewTransition", {value: undefined});
        Object.defineProperty(window, "localStorage", {value: {setItem: () => {}}});
        window.sizes = [];
        window.released = [];
        window.grecaptcha = {reset: id => window.released.push(id), render: (widget, options) => {
            if (options.size === "normal") window.previousCheckbox = options;
            window.sizes.push(options.size);
            options['error-callback']();
            options['expired-callback']();
            options.callback();
            return window.sizes.length - 1;
        }};
    }""")
    page.add_script_tag(content=SOURCE)
    assert page.locator("html").get_attribute("data-theme") == "dark"
    page.locator("[data-theme-toggle]").click()
    assert page.locator("html").get_attribute("data-theme") == "light"
    assert page.locator("#connection").is_visible()
    page.evaluate("""() => {
        window.auditfletchCaptchaReady();
    }""")
    assert page.evaluate("window.sizes") == ["compact", "normal"]
    page.locator("[data-captcha-widget]").last.evaluate("slot => slot.style.width = '290px'")
    page.wait_for_function("window.sizes.length === 3")
    assert page.evaluate("window.released") == [1]
    assert page.evaluate("window.sizes[2]") == "compact"
    page.evaluate("window.previousCheckbox['expired-callback']()")
    assert page.locator(".captcha-error").last.inner_text() == ""
    page.context.set_offline(False)
    page.wait_for_function("document.querySelector('#connection').textContent.includes('online')")
    page.evaluate("document.forms[0].requestSubmit()")
    assert page.locator("form").first.get_attribute("aria-busy") == "true"
    page.clock.fast_forward(31000)
    assert page.locator("#connection").is_hidden()
    assert page.locator("form").first.get_attribute("aria-busy") is None


def check_choices(page):
    page.clock.install()
    page.set_content("""
        <template id="ridge-guide"><svg aria-hidden="true"><path/></svg></template>
        <form>
          <label for="search">Status</label>
          <select id="search" name="status" aria-describedby="hint" required>
            <option value="">---------</option>
            <option value="active">Active</option>
            <option value="retired" disabled>Retired</option>
            <option value="review">Review</option>
          </select>
          <span id="hint">Filter this list</span>
          <select aria-label="Owner" disabled><option>Owner</option></select>
          <input name="notes">
          <select aria-label="Severity"><option>Low</option><option>Medium</option></select>
        </form>
        <button id="outside">Outside</button>
    """)
    page.locator('form').evaluate("""form => {
        form.insertAdjacentHTML("beforeend", "<select><option>Unlabelled</option></select>");
    }""")
    page.evaluate("""() => {
        window.nativeShow = HTMLElement.prototype.showPopover;
        HTMLElement.prototype.showPopover = undefined;
    }""")
    page.add_script_tag(content=CHOICES)
    assert not page.locator(".choice-field").count()
    page.evaluate("() => { HTMLElement.prototype.showPopover = window.nativeShow; }")
    page.add_script_tag(content=CHOICES)
    page.locator("select").first.evaluate("""select => {
        window.selected = [];
        select.addEventListener('change', () => selected.push(select.value));
    }""")
    trigger = page.get_by_role("combobox", name="Status")
    assert page.get_by_role("combobox", name="Owner").is_disabled()
    assert trigger.get_attribute("aria-required") == "true"
    assert trigger.get_attribute("aria-describedby") == "hint"
    page.locator("form").evaluate("form => form.requestSubmit()")
    assert trigger.get_attribute("aria-invalid") == "true"
    assert trigger.get_attribute("aria-expanded") == "true"
    trigger.press("ArrowDown")
    trigger.press("ArrowDown")
    trigger.press("ArrowDown")
    trigger.press("Enter")
    assert trigger.inner_text() == "Review"
    trigger.click()
    page.get_by_role("option", name="Retired").evaluate("option => option.click()")
    assert trigger.get_attribute("aria-expanded") == "true"
    page.get_by_role("option", name="Active", exact=True).click()
    assert page.evaluate('new FormData(document.forms[0]).get("status")') == "active"
    assert page.evaluate("selected") == ["review", "active"]
    trigger.press("ArrowUp")
    trigger.press("End")
    trigger.press("Home")
    page.clock.fast_forward(700)
    trigger.press("z")
    trigger.press("Escape")
    assert trigger.inner_text() == "Active"
    trigger.evaluate("""button => {
        for (const key of ["r", "e"]) button.dispatchEvent(new KeyboardEvent("keydown", {key}));
    }""")
    trigger.press("Space")
    assert trigger.inner_text() == "Review"
    trigger.click()
    trigger.click()
    page.locator("#search").focus()
    trigger.press("Enter")
    trigger.press("Enter")
    assert page.evaluate("selected") == ["review", "active", "review"]
    trigger.press("Control+a")
    trigger.press("Meta+b")
    trigger.press("Alt+x")
    trigger.press("F4")
    trigger.click()
    trigger.press("Tab")
    assert trigger.get_attribute("aria-expanded") == "false"
    page.locator("form").evaluate("form => form.reset()")
    assert trigger.inner_text() == "No selection"
    trigger.click()
    page.locator(".choice-panel:popover-open").dispatch_event("click")
    page.locator(".choice-panel:popover-open").dispatch_event("scroll")
    assert trigger.get_attribute("aria-expanded") == "true"
    page.locator("#outside").click()
    assert trigger.get_attribute("aria-expanded") == "false"
    target = page.get_by_role("combobox", name="Severity")
    target.evaluate("button => button.style.marginTop = '550px'")
    target.click()
    page.set_viewport_size({"width": 332, "height": 580})
    page.wait_for_selector('.choice-panel:popover-open', state="hidden")
    assert not page.locator(".choice-panel:popover-open").count()
    target.click()
    page.evaluate("window.dispatchEvent(new Event('resize'))")
    assert target.get_attribute("aria-expanded") == "false"

    page.add_style_tag(content="html { scroll-behavior: smooth; }")
    page.locator("#outside").focus()
    target.evaluate("button => button.style.marginTop = '1200px'")
    target.focus()
    target.press("Enter")
    page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
    assert target.get_attribute("aria-expanded") == "true"
    page.evaluate("window.dispatchEvent(new Event('scroll'))")
    page.evaluate("document.dispatchEvent(new Event('scroll'))")
    assert target.get_attribute("aria-expanded") == "true"
    # A second focus scroll can move the trigger slightly after Enter opens the popup.
    page.evaluate("window.scrollBy({top: -2, behavior: 'instant'})")
    page.wait_for_function("""() => {
        const panel = document.querySelector(".choice-panel:popover-open");
        if (!panel) return false;
        const trigger = panel.previousElementSibling.getBoundingClientRect();
        const list = panel.getBoundingClientRect();
        return Math.abs(trigger.top - list.bottom - 9) < 1;
    }""")
    assert target.get_attribute("aria-expanded") == "true"
    assert target.evaluate("button => document.activeElement === button")
    page.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
    page.wait_for_function("!document.querySelector('.choice-panel:popover-open')")


def check_record_search(page):
    page.set_content("""
        <form class="record-search" action="https://workspace.example.test/search/">
          <label><input type="checkbox" name="assigned" value="me">Assigned to me</label>
          <div class="search-anchor">
            <input name="q" type="search">
            <button type="button" class="suggestion-toggle" hidden>Suggestions</button>
            <button type="submit">Search</button>
            <div class="search-suggestions"><a href="?q=first">First</a><a href="?q=last">Last</a></div>
          </div>
        </form>
        <button type="button">Outside</button>
        <template id="search-progress"><div class="search-progress">Searching</div></template>
    """)
    page.add_script_tag(content=SEARCH)
    field = page.locator("input[type=search]")
    panel = page.locator(".search-suggestions")
    toggle = page.locator(".suggestion-toggle")
    assert panel.is_hidden()
    field.click()
    assert panel.is_visible()
    field.press("ArrowUp")
    assert page.locator("a:focus").inner_text() == "Last"
    page.keyboard.press("ArrowDown")
    assert field.evaluate("element => element === document.activeElement")
    field.press("ArrowDown")
    assert page.locator("a:focus").inner_text() == "First"
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowUp")
    page.keyboard.press("Escape")
    assert panel.is_hidden()
    field.press("Escape")
    toggle.click()
    toggle.press("ArrowDown")
    assert toggle.get_attribute("aria-expanded") == "true"
    toggle.click()
    assert panel.is_hidden()
    field.focus()
    field.press("Tab")
    assert panel.is_visible()
    page.locator("[name=assigned]").focus()
    assert panel.is_hidden()
    field.focus()
    field.evaluate("node => node.blur()")
    page.get_by_text("Outside", exact=True).click()
    assert panel.is_hidden()

    # Control completion order even when the browser has already cancelled a request.
    page.evaluate("""() => {
        window.requests = [];
        window.fetch = (url, options) => new Promise((resolve, reject) => {
            requests.push({url, signal: options.signal, resolve, reject});
        });
    }""")
    field.fill("a")
    field.fill("ac")
    page.wait_for_function("requests.length === 1")
    assert panel.inner_text() == "Searching"
    field.fill("access")
    page.wait_for_function("requests.length === 2")
    assert page.evaluate("requests[0].signal.aborted")
    page.evaluate("""() => {
        requests[1].resolve(new Response('<a href="?q=access">Access</a>'));
        requests[0].resolve(new Response('Old query'));
    }""")
    page.get_by_text("Access", exact=True).wait_for()
    assert panel.inner_text() == "Access"
    field.fill("missing")
    page.wait_for_function("requests.length === 3")
    field.fill("other")
    page.wait_for_function("requests.length === 4")
    page.evaluate("() => { requests[2].reject(new Error()); requests[3].resolve(new Response('', {status: 503})); }")
    page.get_by_text("Suggestions unavailable.", exact=False).wait_for()
    page.locator("[name=assigned]").check()
    page.wait_for_function("requests.length === 5")
    assert page.evaluate("new URL(requests[4].url).searchParams.get('assigned')") == "me"
    page.evaluate("() => requests[4].resolve({ok: true, redirected: true})")
    page.get_by_text("Suggestions unavailable.", exact=False).wait_for()
    field.fill("retry")
    page.wait_for_function("requests.length === 6")
    page.evaluate("() => requests[5].reject(new Error())")
    page.get_by_text("Suggestions unavailable.", exact=False).wait_for()


def collect(page, counts):
    coverage = page.evaluate("Object.values(window.__coverage__)[0]")
    for metric in ("s", "f", "b"):
        for key, value in coverage[metric].items():
            hits = value if isinstance(value, list) else [value]
            line = coverage[{"s": "statementMap", "f": "fnMap", "b": "branchMap"}[metric]][key]
            start = (line.get("loc") or line)["start"]["line"]
            for index, hit in enumerate(hits):
                entry = (metric, coverage["path"], start, key, index)
                counts[entry] = counts.get(entry, 0) + hit


if __name__ == "__main__":
    totals = {}
    with sync_playwright() as runner:
        browser = runner.chromium.launch()
        try:
            for check in (
                check_forms, check_connection, check_navigation, check_workflow,
                check_recovery, check_preferences, check_choices, check_record_search,
            ):
                page = browser.new_page(viewport={"width": 390, "height": 850})
                page.set_default_timeout(4500)
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                check(page)
                collect(page, totals)
                assert not errors, errors
                page.close()
                print(check.__name__, "passed")
        finally:
            browser.close()
    measured = {Path(entry[1]).resolve() for entry in totals}
    expected = {path.resolve() for path in SCRIPT.parent.rglob("*.js")}
    assert measured == expected, f"Script coverage mismatch: {measured ^ expected}"
    for key in ("s", "f", "b"):
        entries = [entry for entry in totals if entry[0] == key]
        print(key, len(entries), "missing", [entry[1:] for entry in entries if not totals[entry]])
    assert {entry[0] for entry in totals} == {"s", "f", "b"}
    assert all(totals.values()), "Incomplete application script coverage"
