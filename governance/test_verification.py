"""Functional checks for provider boundaries and code lifetimes."""

import json
from datetime import timedelta
from io import BytesIO
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError
from urllib.parse import parse_qs

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.mail import send_mail
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .antibot import captcha_context, human_check
from .identity import code_hash, send_code
from .models import EmailActivation, PasswordRecovery


@override_settings(
    RECAPTCHA_MODE="adaptive", RECAPTCHA_HOSTS={"app.example.test"}, RECAPTCHA_MIN_SCORE=0.55,
    RECAPTCHA_SITE_KEY="primary-site", RECAPTCHA_SECRET_KEY="primary-test",
    RECAPTCHA_V2_SITE_KEY="checkbox-site", RECAPTCHA_V2_SECRET_KEY="checkbox-test",
)
class ChallengeTests(SimpleTestCase):
    def setUp(self):
        self.request = RequestFactory().post("/", {"g-recaptcha-response": "test-token"})
        self.request.session = {}

    def check(self, **fields):
        payload = {"success": True, "hostname": "app.example.test", **fields}
        with patch("governance.antibot.urlopen", return_value=BytesIO(json.dumps(payload).encode())) as provider:
            passed = human_check(self.request, "signup")
        self.secret = parse_qs(provider.call_args.args[0].data.decode())["secret"]
        return passed

    def test_step_up_is_short_lived_and_scoped(self):
        self.assertTrue(self.check(action="signup", score=0.55))
        self.assertEqual(self.secret, ["primary-test"])
        for fields in [{"action": "login", "score": 0.05}, {"score": "0.91"}, {"action": "signup", "score": 2}]:
            self.assertFalse(self.check(**fields))
        self.assertEqual(self.request.session, {})
        self.assertFalse(self.check(action="signup", score=0.12))
        self.assertEqual(captcha_context("login", self.request)["captcha_mode"], "v3")
        self.assertEqual(captcha_context("signup", self.request)["captcha_site_key"], "checkbox-site")
        self.assertFalse(self.check(hostname="other.example.test"))
        self.assertTrue(self.check())
        self.assertEqual(self.secret, ["checkbox-test"])
        self.assertEqual(captcha_context("signup", self.request)["captcha_mode"], "v3")
        self.assertFalse(self.check(action="signup", score=0))
        with patch("governance.antibot.time.time", return_value=10**11):
            self.assertEqual(captcha_context("signup", self.request)["captcha_mode"], "v3")

    def test_invalid_responses_and_trap(self):
        for response in (b"{}",
                         b'{"success": true, "hostname": null}', b"bad json"):
            with patch("governance.antibot.urlopen", return_value=BytesIO(response)):
                self.assertFalse(human_check(self.request, "login"))
        trap = RequestFactory().post("/", {"office_website": ["filled", ""]})
        self.assertFalse(human_check(trap, "login"))


@override_settings(EMAIL_BACKEND="governance.mail.ResendBackend", RESEND_API_KEY="fixture-only")
class DeliveryTests(SimpleTestCase):
    @staticmethod
    def deliver():
        return send_mail("Review", "Synthetic", None, ["synthetic@example.test"])

    def test_retry_reuses_the_same_message_identity(self):
        accepted = MagicMock()
        accepted.__enter__.return_value.status = 200
        accepted.__enter__.return_value.read.return_value = b'{"id":"queued"}'
        with patch("governance.mail.urlopen", side_effect=[TimeoutError, accepted]) as transport:
            self.assertEqual(self.deliver(), 1)
        first, retry = transport.call_args_list
        key = first.args[0].get_header("Idempotency-key")
        self.assertTrue(key)
        self.assertEqual(key, retry.args[0].get_header("Idempotency-key"))

    def test_bad_receipts_and_rejections_do_not_report_success(self):
        with patch("governance.mail.urlopen") as transport:
            receipt = transport.return_value.__enter__.return_value
            receipt.status = 200
            for data in (b'{}', b'[]', b'not-json'):
                receipt.read.return_value = data
                with self.assertRaises(OSError):
                    self.deliver()
            transport.side_effect = HTTPError("https://api.resend.com/emails", 403, "Denied", {}, None)
            with self.assertRaises(OSError):
                self.deliver()


@override_settings(REQUIRE_EMAIL_VERIFICATION=True, EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class VerificationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = get_user_model().objects.create_user(
            username="demo@example.test", email="demo@example.test", password="Synthetic-Example!84", is_active=False,
        )

    def test_expiration_boundary_and_purpose(self):
        with patch("governance.identity.secrets.randbelow", return_value=43):
            self.assertTrue(send_code(self.user, "activate"))
        challenge = EmailActivation.objects.get(user=self.user)
        self.assertEqual(challenge.expires_at - challenge.issued_at, timedelta(minutes=10))
        self.assertEqual(challenge.token_hash, code_hash(self.user, "activate", "000043"))
        self.assertNotEqual(challenge.token_hash, code_hash(self.user, "reset", "000043"))
        with patch("governance.identity.timezone.now", return_value=challenge.expires_at):
            response = self.client.post(reverse("activate"), {"email": self.user.email, "code": "000043"})
        self.assertEqual(response.status_code, 400)

    def test_failed_delivery_can_be_retried(self):
        with patch("governance.identity.send_mail", return_value=0):
            self.assertFalse(send_code(self.user, "activate"))
        self.assertLessEqual(EmailActivation.objects.get(user=self.user).expires_at, timezone.now())
        self.assertRedirects(self.client.post(reverse("resend_activation"), {"email": self.user.email}), reverse("activate"))
        self.assertGreater(EmailActivation.objects.get(user=self.user).expires_at, timezone.now())
        self.assertFalse(PasswordRecovery.objects.filter(user=self.user).exists())

    def test_verification_forms_check_the_honeypot(self):
        for name in ("activate", "password_reset_confirm"):
            url = reverse(name)
            self.assertContains(self.client.get(url), 'name="office_website"')
            self.assertContains(self.client.post(url, {"office_website": "filled"}), "security check", status_code=400)

    def test_local_mailbox_and_successful_use(self):
        from email import policy
        from email.parser import BytesParser
        from pathlib import Path
        from tempfile import TemporaryDirectory

        backend = "django.core.mail.backends.filebased.EmailBackend"
        with TemporaryDirectory() as folder, self.settings(EMAIL_BACKEND=backend, EMAIL_FILE_PATH=folder):
            with patch("governance.identity.secrets.randbelow", side_effect=[81, 82]):
                self.assertTrue(send_code(self.user, "activate"))
                self.assertTrue(send_code(self.user, "activate"))
            # The Django file backend can append multiple messages to the same log.
            messages = [
                message for item in Path(folder).glob("*.log")
                for message in item.read_bytes().split(b"-" * 79 + b"\n") if message.strip()
            ]
            self.assertEqual(len(messages), 2)
            for message in messages:
                envelope = BytesParser(policy=policy.default).parsebytes(message)
                self.assertEqual(envelope["To"], self.user.email)
                self.assertIn("10 minutes", envelope.get_body(("html",)).get_content())
                self.assertIn("10 minutes", envelope.get_body(("plain",)).get_content())
        url = reverse("activate")
        values = {"email": self.user.email}
        self.assertEqual(self.client.post(url, {**values, "code": "000081"}).status_code, 400)
        latest = {**values, "code": "000082"}
        self.assertRedirects(self.client.post(url, latest), reverse("login"))
        self.assertEqual(self.client.post(url, latest).status_code, 400)

    def test_rejected_signup_delivery_and_retry(self):
        data = {
            "email": "new@example.test", "organization": "Delivery team",
            "password1": "Sample-Console-Example!49", "password2": "Sample-Console-Example!49", "accept_terms": "on",
        }
        with patch("governance.identity.send_mail", side_effect=OSError):
            response = self.client.post(reverse("signup"), data, follow=True)
        self.assertContains(response, "send your code", status_code=503)
        self.assertContains(response, reverse("resend_activation"), status_code=503)
        self.assertFalse(get_user_model().objects.get(username=data["email"]).is_active)

    @override_settings(RECAPTCHA_MODE="adaptive", RECAPTCHA_HOSTS={"account.example.test"},
                       RECAPTCHA_SITE_KEY="public-v3", RECAPTCHA_V2_SITE_KEY="public-v2",
                       RECAPTCHA_V2_SECRET_KEY="synthetic-v2")
    def test_checkbox_on_recovery(self):
        primary = {"success": True, "hostname": "account.example.test", "score": 0.02, "action": "password_reset"}
        step_up = {"success": True, "hostname": "account.example.test"}
        url = reverse("password_reset")
        self.assertContains(self.client.get(url), 'data-captcha-key="public-v3"')
        with patch("governance.antibot.urlopen", side_effect=[BytesIO(json.dumps(data).encode()) for data in (primary, step_up)]):
            values = {"email": self.user.email, "g-recaptcha-response": "fixture"}
            response = self.client.post(url, values)
            self.assertContains(response, 'data-sitekey="public-v2"', status_code=400)
            self.assertRedirects(self.client.post(url, values), reverse("password_reset_confirm"))
        self.assertContains(self.client.get(url), 'data-captcha-key="public-v3"')
