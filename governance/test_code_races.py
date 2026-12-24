"""Parallel requests to the activation and recovery forms using independent database connections."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier, Event
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import close_old_connections, connections
from django.test import Client, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .identity import code_hash, send_code
from .models import EmailActivation, PasswordRecovery


@override_settings(
    RECAPTCHA_MODE="off",
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
class ConcurrentCodes(TransactionTestCase):
    def setUp(self):
        cache.clear()
        self.email = "concurrent@example.test"
        self.user = get_user_model().objects.create_user(
            username=self.email, email=self.email, password="Demo-Candidate!8249", is_active=False,
        )

    def issue(self, purpose):
        with patch("governance.identity.secrets.randbelow", return_value=34567):
            self.assertTrue(send_code(self.user, purpose))

    @staticmethod
    def worker(function, *args):
        close_old_connections()
        try:
            return function(*args)
        finally:
            connections.close_all()

    def submit_simultaneously(self, endpoint, payloads):
        gate = Barrier(len(payloads))

        def submit(payload):
            client = Client()
            gate.wait(timeout=20)
            return client.post(reverse(endpoint), payload).status_code

        with ThreadPoolExecutor(max_workers=len(payloads)) as pool:
            tasks = [pool.submit(self.worker, submit, data) for data in payloads]
            return [task.result(timeout=45) for task in tasks]

    def test_only_one_request_activates_an_account(self):
        self.issue("activate")
        requests = [{"email": self.email, "code": "034567"}] * 4
        self.assertCountEqual(self.submit_simultaneously("activate", requests), [302, 400, 400, 400])
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)
        self.assertFalse(EmailActivation.objects.filter(user=self.user).exists())

    def test_password_reset_has_one_winner_and_no_stale_reissue(self):
        self.user.is_active = True
        self.user.save()
        self.issue("reset")
        passwords = ["Synthetic-1st!Choice-87", "Synthetic-2nd!Choice-98"]
        requests = [
            {"email": self.email, "code": "034567", "new_password1": value, "new_password2": value}
            for value in passwords
        ]
        responses = self.submit_simultaneously("password_reset_confirm", requests)
        self.assertCountEqual(responses, [302, 400])
        self.assertFalse(send_code(self.user, "reset"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(passwords[responses.index(302)]))
        self.assertFalse(PasswordRecovery.objects.filter(user=self.user).exists())

    def test_simultaneous_mistakes_never_lose_attempts(self):
        self.issue("activate")
        attempts = [{"email": self.email, "code": "123456"}] * 6
        self.assertEqual(self.submit_simultaneously("activate", attempts), [400] * 6)
        self.assertEqual(EmailActivation.objects.get(user=self.user).attempts, 5)
        denied = self.client.post(reverse("activate"), {"email": self.email, "code": "034567"})
        self.assertEqual(denied.status_code, 400)

    def test_a_pending_send_cannot_be_verified_or_replaced(self):
        started, release = Event(), Event()

        def delayed_receipt(*args, **kwargs):
            started.set()
            self.assertTrue(release.wait(timeout=20))
            return 1

        with patch("governance.identity.send_mail", side_effect=delayed_receipt) as transport, patch(
            "governance.identity.secrets.randbelow", return_value=34567,
        ), ThreadPoolExecutor(max_workers=1) as pool:
            delivery = pool.submit(self.worker, send_code, self.user, "activate")
            try:
                self.assertTrue(started.wait(timeout=20))
                self.assertFalse(send_code(self.user, "activate"))
                post = {"email": self.email, "code": "034567"}
                self.assertEqual(self.client.post(reverse("activate"), post).status_code, 400)
                self.assertEqual(EmailActivation.objects.get(user=self.user).attempts, 0)
                self.assertEqual(transport.call_count, 1)
            finally:
                release.set()
            self.assertTrue(delivery.result(timeout=20))
        self.assertEqual(self.client.post(reverse("activate"), post).status_code, 302)

    def test_late_failure_cannot_expire_the_newer_code(self):
        started, release = Event(), Event()

        def delayed_failure(*args, **kwargs):
            started.set()
            self.assertTrue(release.wait(timeout=20))
            return 0

        with patch("governance.identity.send_mail", side_effect=delayed_failure), patch(
            "governance.identity.secrets.randbelow", return_value=45678,
        ), ThreadPoolExecutor(max_workers=1) as pool:
            delivery = pool.submit(self.worker, send_code, self.user, "activate")
            try:
                self.assertTrue(started.wait(timeout=20))
                EmailActivation.objects.filter(user=self.user).update(delivery_pending_until=timezone.now() - timedelta(seconds=1))
                with patch("governance.identity.send_mail", return_value=1):
                    self.issue("activate")
            finally:
                release.set()
            self.assertFalse(delivery.result(timeout=20))
        challenge = EmailActivation.objects.get(user=self.user)
        self.assertEqual(challenge.token_hash, code_hash(self.user, "activate", "034567"))
        self.assertGreater(challenge.expires_at, timezone.now())
        self.assertIsNone(challenge.delivery_pending_until)
