import json
from io import BytesIO
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError
from django.core.mail import send_mail
from django.test import SimpleTestCase, override_settings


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
