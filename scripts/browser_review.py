"""Run explicitly with pytest against Django's isolated test database."""

import hashlib
import json
import os
import re
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from playwright.sync_api import expect, sync_playwright

from governance.identity import send_activation
from governance.models import Decision, Event, EvidenceFile, Organization, Record, WorkspacePolicy
from governance.tests import create_member
from governance.workflows import record_event, verify_event


ENGINE = os.environ.get("REVIEW_BROWSER", "chromium")
if ENGINE not in {"chromium", "firefox", "webkit"}:
    raise ValueError("REVIEW_BROWSER must be chromium, firefox or webkit")


@override_settings(
    DEBUG=True, SESSION_COOKIE_SECURE=False, SECURE_SSL_REDIRECT=False,
    CSRF_COOKIE_SECURE=False, REQUIRE_EMAIL_VERIFICATION=False, EVIDENCE_MODE="local",
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
)
class BrowserReview(StaticLiveServerTestCase):
    def setUp(self):
        cache.clear()
        self.org = Organization.objects.create(name="Synthetic review")
        WorkspacePolicy.objects.create(organization=self.org, revision=1, independent_review=True, require_proof=True)
        self.people = {
            role: create_member(f"review-{role}@example.test", self.org, role).user
            for role in ("auditor", "owner", "reviewer", "contributor", "policy", "observer")
        }
        self.audit = self.seed("audits", "Privileged access", "auditor", "planned",
                               checklist="[x] Compare the administrator list", sample="24 accounts, one departure")
        self.finding = self.seed("findings", "Former administrator", "auditor", "open", related=self.audit)
        self.action = self.seed("actions", "Remove access", "owner", "open", related=self.finding)
        control = self.seed("controls", "Account lifecycle", "owner", "active")
        self.policy = self.seed("policies", "Access policy", "policy", "draft", related=control, review_days=90)
        request = self.seed("requests", "Updated access list", "owner", "submitted", related=control)
        self.proof = self.seed("evidence", "Fresh export", "contributor", "submitted", related=request)
        content = b"account,access\nservice,approved\n"
        EvidenceFile.objects.create(
            record=self.proof, filename="review.csv", content=content, size=len(content),
            sha256=hashlib.sha256(content).hexdigest(), scan_state="local",
        )

    def seed(self, kind, title, role, status, **data):
        actor = self.people[role]
        record = Record.objects.create(
            kind=kind, title=title, owner=actor, created_by=actor, organization=self.org,
            description="Browser review example", status=status, **data,
        )
        record_event(record, actor, "Created")
        return record

    def login(self, browser, role):
        context = browser.new_context(base_url=self.live_server_url, viewport={"width": self.width, "height": 900})
        page = context.new_page()
        page.set_default_timeout(15000)
        page.goto(reverse("login"))
        page.locator("input[name=username]").fill(self.people[role].email)
        page.locator("input[name=password]").fill('Example-Only-Password!83')
        page.locator("form button[type=submit]").last.click()
        page.wait_for_url("**" + reverse("dashboard"))
        return page

    def change(self, role, record, target, expected=302, note=None):
        page = self.pages[role]
        page.goto(reverse("record_detail", args=[record.pk]))
        form = page.locator("form.transition-form")
        form.locator('[name=status]').select_option(target)
        form.locator('[name=note]').fill(note if note is not None else f"Reviewed the sample before moving to {target}.")
        with page.expect_navigation(), page.expect_response(lambda res: res.request.method == "POST") as result:
            form.locator('button[type=submit]').click()
        assert result.value.status == expected, (role, record.kind, target, result.value.status)
        assert page.evaluate("document.body.scrollWidth <= innerWidth"), (role, record.kind)

    @override_settings(
        RECAPTCHA_MODE="adaptive", RECAPTCHA_HOSTS={"127.0.0.1"}, RECAPTCHA_MIN_SCORE=0.5,
        RECAPTCHA_SITE_KEY="score-fixture", RECAPTCHA_SECRET_KEY="fixture-a",
        RECAPTCHA_V2_SITE_KEY="checkbox-fixture", RECAPTCHA_V2_SECRET_KEY="fixture-b",
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    )
    def test_email_code_with_provider_step_up(self):
        user = self.people["auditor"]
        user.is_active = False
        user.save(update_fields=["is_active"])
        self.assertTrue(send_activation(user))
        first = mail.outbox[-1].body
        responses = [
            {"success": True, "hostname": "127.0.0.1", "score": 0.2, "action": "resend"},
            {"success": True, "hostname": "127.0.0.1"},
            {"success": True, "hostname": "127.0.0.1", "score": 0.9, "action": "verify_email"},
        ]
        fixtures = [BytesIO(json.dumps(body).encode()) for body in responses]
        with sync_playwright() as runner, runner[ENGINE].launch() as browser, patch(
            "governance.antibot.urlopen", side_effect=fixtures,
        ) as provider:
            page = browser.new_page(base_url=self.live_server_url, viewport={"width": 375, "height": 820})
            page.set_default_timeout(15000)
            page.route("https://www.google.com/recaptcha/api.js*", lambda route: route.fulfill(
                content_type="application/javascript",
                body="""
                    window.grecaptcha = {
                        ready(callback) { callback(); },
                        execute() { return Promise.resolve("score-fixture"); },
                        reset() {},
                        render(element, options) {
                            element.style.width = options.size === "compact" ? "164px" : "304px";
                            element.style.height = options.size === "compact" ? "144px" : "78px";
                            const checkbox = document.createElement("input");
                            checkbox.type = "checkbox";
                            checkbox.name = "g-recaptcha-response";
                            checkbox.value = "checkbox-fixture";
                            element.append(checkbox);
                        }
                    };
                    const callback = new URL(document.currentScript.src).searchParams.get("onload");
                    if (callback) window[callback]();
                """,
            ))
            page.goto(reverse("resend_activation"))
            page.locator("[name=email]").fill(user.email)
            page.locator('button[type="submit"]').last.click()
            widget = page.locator("[data-captcha-widget] > div")
            widget.wait_for()
            for width in (375, 320, 1366, 390):
                page.set_viewport_size({"width": width, "height": 820})
                page.wait_for_function("""() => {
                    const slot = document.querySelector('[data-captcha-widget]');
                    return slot.firstElementChild.offsetWidth === (slot.clientWidth < 304 ? 164 : 304);
                }""")
                geometry = widget.evaluate("""widget => {
                    const box = widget.getBoundingClientRect();
                    const button = widget.closest('form').querySelector('button[type=submit]').getBoundingClientRect();
                    return [Math.abs(box.left + box.width/2 - button.left - button.width/2),
                            button.top - box.bottom, document.documentElement.scrollWidth - innerWidth];
                }""")
                self.assertLess(geometry[0], 1)
                self.assertGreater(geometry[1], 6)
                self.assertLessEqual(geometry[2], 0)
            page.locator("[data-captcha-widget] input").check()
            self.assertEqual(len(mail.outbox), 1)
            self.assertEqual(page.locator("[name=email]").input_value(), user.email)
            page.locator('button[type="submit"]').last.click()
            page.wait_for_url("**" + reverse("activate"))
            self.assertEqual(len(mail.outbox), 2)
            self.assertNotEqual(first, mail.outbox[-1].body)
            code = re.search(r"code is ([0-9]{6})", mail.outbox[-1].body)[1]
            page.locator("#code").fill(code)
            page.locator('button[type="submit"]').last.click()
            page.wait_for_url("**" + reverse("login"))
            self.assertEqual(provider.call_count, 3)
        user.refresh_from_db()
        self.assertTrue(user.is_active)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", RECAPTCHA_MODE="off")
    def test_recovery_retry_and_new_session(self):
        with sync_playwright() as runner, runner[ENGINE].launch() as browser:
            user = self.people["owner"]
            page = browser.new_page(base_url=self.live_server_url, viewport={"width": 390, "height": 860})
            page.goto(reverse("password_reset"))
            page.locator("input[name=email]").fill(user.email)
            page.locator("form button[type=submit]").last.click()
            page.wait_for_url("**" + reverse("password_reset_confirm"))
            self.assertEqual(len(mail.outbox), 1)
            code = re.search(r"code is ([0-9]{6})", mail.outbox[-1].body)[1]
            typo = str((int(code) + 1) % 1_000_000).zfill(6)
            password = "Mock-Review!Passphrase-46"
            for value, expected in [(typo, 400), (code, 302)]:
                page.locator("#code").fill(value)
                page.locator("[name=new_password1]").fill(password)
                page.locator("[name=new_password2]").fill(password)
                with page.expect_response(lambda response: response.request.method == "POST") as sent:
                    page.locator("form button[type=submit]").last.click()
                self.assertEqual(sent.value.status, expected)
                if expected == 400:
                    page.get_by_role("alert").first.wait_for()
                    self.assertEqual(page.locator("#email").input_value(), user.email)
            page.wait_for_url("**" + reverse("password_reset_complete"))
            page.goto(reverse("login"))
            page.locator("input[name=username]").fill(user.email)
            page.locator("input[name=password]").fill(password)
            page.locator("form button[type=submit]").last.click()
            page.wait_for_url("**" + reverse("dashboard"))
            self.assertTrue(page.evaluate("document.body.scrollWidth <= innerWidth"))

    def test_mobile_conflict_and_keyboard_recovery(self):
        self.width = 390
        with sync_playwright() as runner, runner[ENGINE].launch() as browser:
            page = self.login(browser, "auditor")
            menu = page.get_by_role("button", name="Open navigation")
            menu.press("Enter")
            self.assertEqual(menu.get_attribute("aria-expanded"), "true")
            page.keyboard.press("Escape")
            self.assertTrue(menu.evaluate("element => document.activeElement === element"))

            url = reverse("record_detail", args=[self.audit.pk])
            page.goto(url)
            second = page.context.new_page()
            second.goto(url)
            for tab, expected in ((page, 302), (second, 409)):
                form = tab.locator("form.transition-form")
                submit = form.locator("button[type=submit]")
                with tab.expect_response(lambda response: response.request.method == "POST") as sent:
                    submit.click()
                self.assertEqual(sent.value.status, expected)
            self.assertIn("Record updated", second.locator("main h1").inner_text())
            second.get_by_role("link", name="Return to record").press("Enter")
            second.wait_for_url("**" + url)
            self.assertEqual(second.locator("form.transition-form input[name=version]").input_value(), "2")
            self.assertTrue(second.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        self.audit.refresh_from_db()
        self.assertEqual(self.audit.version, 2)
        self.assertEqual(self.audit.status, "in_progress")

    def test_guest_error_recovery(self):
        with sync_playwright() as runner, runner[ENGINE].launch() as browser:
            page = browser.new_page(base_url=self.live_server_url, viewport={"width": 320, "height": 800})
            self.assertEqual(page.goto("/gudie/").status, 404)
            page.locator("main p a").press("Enter")
            page.wait_for_url("**" + reverse("guide"))
            page.goto(reverse("login"))
            page.locator("input[name=username]").fill("local@example.test")
            page.locator("input[name=password]").fill("test input")
            with patch("governance.middleware.rate_count", return_value=11), page.expect_navigation() as blocked:
                page.locator("form button[type=submit]").last.click()
            self.assertEqual(blocked.value.status, 429)
            self.assertEqual(blocked.value.headers["retry-after"], "60")
            self.assertIn("1 minute", page.locator("main p").inner_text())
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
            page.get_by_role("link", name="Return to sign in").press("Enter")
            page.locator("input[name=username]").wait_for()

    def test_search_progress_and_superseded_query(self):
        self.width = 390
        with sync_playwright() as runner, runner[ENGINE].launch() as browser:
            page = self.login(browser, "owner")
            field = page.locator("#overview-search")
            stalled = []
            page.route("**/workspace/search/?q=slow&suggest=1", lambda route: stalled.append(route))
            with page.expect_request("**/workspace/search/?q=slow&suggest=1"):
                field.fill("slow")
            progress = page.locator("#search-options .search-progress")
            self.assertTrue(progress.is_visible())
            self.assertTrue(progress.locator("svg").is_visible())
            page.emulate_media(reduced_motion="reduce")
            self.assertFalse(progress.evaluate("node => node.getAnimations({subtree:true}).length"))
            field.fill("lifecycle")
            match = page.locator("#search-options a").first
            match.wait_for()
            self.assertTrue(progress.is_hidden())
            stalled[0].fulfill(body="Stale result")
            self.assertIn("lifecycle", match.inner_text().lower())
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_search_guidance(self):
        with sync_playwright() as runner, runner[ENGINE].launch() as browser:
            for self.width, role in ((390, "owner"), (1440, "reviewer")):
                page = self.login(browser, role)
                field = page.locator("#overview-search")
                dropdown = page.locator("#search-options")
                self.assertTrue(dropdown.is_hidden())
                field.focus()
                self.assertTrue(dropdown.is_visible())
                self.assertTrue(dropdown.locator("a").first.is_visible())
                field.press("Escape")
                self.assertTrue(dropdown.is_hidden())
                page.locator(".suggestion-toggle").click()
                self.assertTrue(dropdown.is_visible())
                field.fill("no matching synthetic record")
                page.get_by_text("No matches. Try a shorter phrase.").wait_for()
                field.fill("lifecycle")
                term = page.locator(".search-suggestions a[href]").first
                term.wait_for()
                field.press("ArrowDown")
                self.assertTrue(term.evaluate("link => link === document.activeElement"))
                title = term.inner_text()
                self.assertTrue(page.locator("#search-help").is_visible())
                term.press("Enter")
                page.wait_for_url("**" + reverse("workspace_search") + "?q=*")
                self.assertEqual(page.locator("#workspace-search").input_value(), title)
                self.assertTrue(page.locator("a.task").first.is_visible())
                page.locator("#workspace-search").click()
                page.locator("#search-options a").first.wait_for()
                page.locator("main h1").click()
                self.assertTrue(dropdown.is_hidden())
                page.locator(".assigned-filter input").check()
                page.locator("#workspace-search").clear()
                page.locator("#workspace-search").press("Enter")
                page.wait_for_url(lambda url: parse_qs(urlsplit(url).query).get("assigned") == ["me"])
                self.assertTrue(page.locator("#assignment-help").is_visible())
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
                page.context.close()

    def test_search_keyboard_at_reflow_width(self):
        with sync_playwright() as runner, runner[ENGINE].launch() as browser:
            self.width = 320
            page = self.login(browser, "owner")
            page.emulate_media(reduced_motion="reduce")
            skip = page.get_by_role("link", name="Skip to main content")
            if ENGINE == "webkit":
                skip.focus()
            else:
                page.keyboard.press("Tab")
            expect(skip).to_be_focused()
            page.keyboard.press("Enter")
            expect(page.get_by_role("main")).to_be_focused()

            field = page.get_by_role("searchbox", name="Search workspace records")
            panel = page.locator("#search-options")
            toggle = page.locator(".suggestion-toggle")
            expect(field).to_have_accessible_description(re.compile("Search by title"))
            expect(panel).to_have_attribute("aria-live", "polite")
            field.fill("Missing reflow fixture")
            expect(panel).to_contain_text("No matches.")
            expect(toggle).to_have_attribute("aria-expanded", "true")
            field.fill("Account lifecycle")
            result = panel.get_by_role("link", name="Account lifecycle", exact=True)
            expect(result).to_be_visible()
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
            field.press("ArrowDown")
            expect(result).to_be_focused()
            page.keyboard.press("Escape")
            expect(field).to_be_focused()
            expect(panel).to_be_hidden()
            expect(toggle).to_have_attribute("aria-expanded", "false")

    def test_accessible_pages_and_forms(self):
        axe = (Path(__file__).resolve().parents[1] / "node_modules/axe-core/axe.min.js").read_text(encoding="utf-8")
        with sync_playwright() as runner, runner[ENGINE].launch() as browser:
            for width in (390, 1440):
                self.width = width
                guest = browser.new_page(base_url=self.live_server_url, viewport={"width": width, "height": 890})
                for path in ("/", "/guide/", "/33/", reverse("signup"), reverse("login"), reverse("password_reset")):
                    guest.goto(path)
                    self.audit_page(guest, axe)
                guest.close()
                page = self.login(browser, "owner")
                for path in (reverse("dashboard"), reverse("workspace_search"), reverse("reports"), reverse("record_new", args=["controls"])):
                    page.goto(path)
                    self.audit_page(page, axe)
                page.emulate_media(reduced_motion="reduce")
                page.get_by_role("switch", name="Dark mode").press("Space")
                self.audit_page(page, axe)
                page.context.close()

    def audit_page(self, page, axe):
        # Firefox may keep animations in closed menus pending indefinitely.
        page.wait_for_function("""() => document.fonts.status === "loaded" &&
            !document.getAnimations().some(animation =>
                animation.playState === "running" &&
                Number.isFinite(animation.effect.getComputedTiming().endTime) &&
                animation.effect.target?.checkVisibility())
        """, timeout=15000)
        page.evaluate(axe)
        result = page.evaluate("""async () => {
            const report = await axe.run(document, {
                runOnly: {type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]},
                resultTypes: ["violations"],
            });
            return report.violations.map(issue => [issue.id, issue.nodes.map(node => node.target)]);
        }""")
        self.assertFalse(result, (urlsplit(page.url).path, self.width, result))

    def test_workspace_theme(self):
        with sync_playwright() as runner, runner[ENGINE].launch() as browser:
            self.width = 390
            page = self.login(browser, "reviewer")
            switch = page.get_by_role("switch", name="Dark mode")
            page.emulate_media(color_scheme="dark", reduced_motion="reduce")
            page.evaluate("localStorage.setItem('auditfletch-theme', 'system')")
            page.reload()
            self.assertEqual(switch.get_attribute("aria-checked"), "false")
            switch.press("Enter")
            self.assertEqual(switch.get_attribute("aria-checked"), "true")
            page.reload()
            self.assertEqual(page.locator("html").get_attribute("data-theme"), "dark")
            label = page.locator(".metric-label").first
            self.assertEqual(label.evaluate("el => getComputedStyle(el).color"), "rgb(237, 244, 255)")
            switch.press("Space")
            self.assertEqual(switch.get_attribute("aria-checked"), "false")
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
            page.close()

    def submit_record(self, page, kind, title, **values):
        page.goto(reverse("record_new", args=[kind]))
        form = page.locator("form.record-form")
        form.locator("[name=title]").fill(title)
        for key, value in values.items():
            field = form.locator(f"[name={key}]")
            if field.evaluate("element => element.tagName === 'SELECT'"):
                field.select_option(str(value))
            else:
                field.fill(str(value))
        self.submit_form(page)
        return self.opened_record(page, kind)

    def opened_record(self, page, kind):
        page.wait_for_url("**/workspace/record/*/")
        return Record(kind=kind, pk=UUID(urlsplit(page.url).path.strip("/").split("/")[-1]))

    def submit_form(self, page, expected=302):
        with page.expect_navigation(), page.expect_response(lambda response: response.request.method == "POST") as sent:
            page.locator("form.record-form button[type=submit]").click()
        self.assertEqual(sent.value.status, expected)

    def test_risk_and_expiring_exception(self):
        self.width = 390
        for role in ("risk", "admin"):
            self.people[role] = create_member(f"review-{role}@example.test", self.org, role).user
        with sync_playwright() as runner, runner[ENGINE].launch() as browser:
            self.pages = {role: self.login(browser, role) for role in ("admin", "owner", "risk", "reviewer")}
            admin = self.pages["admin"]
            admin.goto(reverse("policy_settings"))
            admin.locator("[name=departments]").fill("Operations / Finance")
            admin.locator("[name=frameworks]").fill("Quarterly review")
            admin.locator("[name=risk_threshold]").fill("12")
            self.submit_form(admin)
            admin.get_by_text("Published revision 2.", exact=False).first.wait_for()

            control = self.submit_record(
                self.pages["owner"], "controls", "Close the ledger",
                department="Operations / Finance", framework="Quarterly review",
            )
            self.change("owner", control, "active")
            risk = self.pages["risk"]
            exposure = self.submit_record(
                risk, "risks", "Late reconciliation", related=control.pk,
                department="Operations / Finance", likelihood=3, impact=4,
            )
            self.change("risk", exposure, "assessed")
            risk.goto(reverse("reports"))
            exposure_link = risk.locator(".rules-grid").get_by_role("link", name=re.compile("Late reconciliation"))
            exposure_link.click()
            risk.wait_for_url("**" + reverse("record_detail", args=[exposure.pk]))

            risk.goto(reverse("record_new", args=["exceptions"]))
            risk.locator("[name=title]").fill("Temporary manual check")
            risk.locator("[name=related]").select_option(str(exposure.pk))
            risk.locator("textarea[name=description]").fill("Two people reconcile the ledger during the migration.")
            today = timezone.localdate()
            risk.locator("[name=due_date]").fill(today.isoformat())
            self.submit_form(risk, 200)
            risk.get_by_text("Choose a future expiry date.").wait_for()
            expiry = today + timedelta(days=30)
            risk.locator("[name=due_date]").fill(expiry.isoformat())
            self.submit_form(risk)
            waiver = self.opened_record(risk, "exceptions")
            self.change("risk", waiver, "review")
            self.change("reviewer", waiver, "approved")
            self.change("reviewer", exposure, "accepted", expected=409, note="")
            self.pages["reviewer"].get_by_text("Document the reason for accepting this risk.").wait_for()
            self.change("reviewer", exposure, "accepted", note="Daily dual review covers the migration window.")
            risk.goto(reverse("reports"))
            self.assertEqual(exposure_link.count(), 0)

        exposure.refresh_from_db()
        self.assertEqual(exposure.risk_score, 12)
        self.assertEqual(exposure.related, control)
        self.assertEqual(exposure.decision_set.get(action="accepted").actor, self.people["reviewer"])
        waiver = Record.objects.get(organization=self.org, kind="exceptions")
        self.assertEqual(waiver.related, exposure)
        self.assertEqual(waiver.decision_set.get(action="approved").expires, expiry)

    def test_request_after_rejected_evidence(self):
        self.width = 1440
        control = self.policy.related
        with sync_playwright() as runner, runner[ENGINE].launch() as browser:
            self.pages = {role: self.login(browser, role) for role in ("owner", "contributor", "reviewer")}
            request = self.submit_record(self.pages["owner"], "requests", "Review period", related=control.pk)
            self.change("owner", request, "submitted", 409)
            page = self.pages["contributor"]
            page.goto(reverse("record_new", args=["evidence"]) + f"?related={request.pk}")
            self.assertEqual(page.locator("[name=related]").input_value(), str(request.pk))
            page.locator("[name=title]").fill("Reconciled accounts")
            today = timezone.localdate()
            page.locator("[name=period_start]").fill(today.isoformat())
            page.locator("[name=period_end]").fill((today - timedelta(days=1)).isoformat())
            upload = page.locator("[name=upload]")
            file = {"name": "review.csv", "mimeType": "text/csv", "buffer": b"account,access\nservice,reviewed\n"}
            upload.set_input_files(file)
            self.submit_form(page, 200)
            page.get_by_text("Enter both dates in chronological order.").wait_for()
            page.locator("[name=period_end]").fill(today.isoformat())
            upload.set_input_files(file)
            self.submit_form(page)
            evidence = self.opened_record(page, "evidence")
            self.change("owner", request, "submitted")
            self.change("contributor", evidence, "review")
            self.change("reviewer", evidence, "rejected")
            self.change("reviewer", request, "accepted", 409)
            self.change("reviewer", evidence, "review", note="Owner confirmed the correct sampling period.")
            self.change("reviewer", evidence, "accepted")
            self.change("reviewer", request, "accepted")
            self.change("reviewer", request, "closed")

        self.assertEqual(request.decision_set.get(action="closed").actor, self.people["reviewer"])
        proof = request.children.get()
        self.assertEqual(proof.artifact.sha256, hashlib.sha256(file["buffer"]).hexdigest())
        self.assertEqual(list(proof.decision_set.order_by("version").values_list("action", flat=True)),
                         ["rejected", "accepted"])

    def test_review(self):
        with sync_playwright() as runner:
            with runner[ENGINE].launch() as browser:
                self.width = 1440
                self.pages = {role: self.login(browser, role) for role in self.people}
                for width in (1440, 390):
                    for page in self.pages.values():
                        page.set_viewport_size({"width": width, "height": 900})
                    self.change("policy", self.policy, "review")
                    self.change("reviewer", self.policy, "approved")
                    policy = self.pages["policy"]
                    policy.goto(reverse("record_detail", args=[self.policy.pk]))
                    policy.locator("form[action$='/attest/'] button").click()

                self.change("auditor", self.audit, "in_progress")
                self.change("auditor", self.audit, "review")
                self.change("reviewer", self.audit, "closed", 409)
                self.change("auditor", self.finding, "review")
                self.change("reviewer", self.finding, "approved")
                self.change("reviewer", self.finding, "closed", 409)
                self.change("contributor", self.proof, "review")
                self.change("reviewer", self.proof, "accepted")
                self.change("owner", self.action, "in_progress")
                self.change("owner", self.action, "review")
                self.change("reviewer", self.action, "closed", 409)
                self.change("reviewer", self.action, "in_progress")

                owner = self.pages["owner"]
                owner.goto(reverse("record_edit", args=[self.action.pk]))
                owner.locator('[name=closure_proof]').select_option(str(self.proof.pk))
                owner.locator("form.record-form button[type=submit]").click()
                owner.wait_for_url("**" + reverse("record_detail", args=[self.action.pk]))
                self.change("owner", self.action, "review")
                self.change("reviewer", self.action, "closed")
                self.change("reviewer", self.finding, "closed")
                self.change("reviewer", self.audit, "closed")
                observer = self.pages["observer"]
                observer.goto(reverse("record_detail", args=[self.audit.pk]))
                assert not observer.locator(".transition-form").count()
                observer.goto(reverse("reports"))
                link = observer.locator('a[href*="template=sandbox"]').get_attribute("href")
                assert urlsplit(link).path == reverse("export")
                report = observer.request.get(link)
                assert report.ok and report.json()["sandbox"]

        for item in (self.action, self.finding, self.audit):
            item.refresh_from_db()
            assert item.status == "closed"
        self.policy.refresh_from_db()
        assert self.policy.due_date == timezone.localdate() + timedelta(days=90)
        assert Decision.objects.filter(record=self.policy, action="attested").count() == 2
        assert all(verify_event(event) for event in Event.objects.filter(organization=self.org))
