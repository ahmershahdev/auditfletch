import json
import uuid
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend


class ResendBackend(BaseEmailBackend):
    """Send Django transactional messages through Resend's HTTPS API."""

    def send_messages(self, email_messages):
        sent = 0
        for message in email_messages or []:
            if not message.recipients():
                continue
            payload = {
                "from": message.from_email or settings.DEFAULT_FROM_EMAIL,
                "to": message.to,
                "subject": message.subject,
                "text": message.body,
            }
            if message.cc:
                payload["cc"] = message.cc
            if message.bcc:
                payload["bcc"] = message.bcc
            if message.reply_to:
                payload["reply_to"] = message.reply_to
            for alternative in getattr(message, "alternatives", []):
                if alternative.mimetype == "text/html":
                    payload["html"] = alternative.content
            request = Request(
                "https://api.resend.com/emails",
                data=json.dumps(payload).encode(),
                headers={
                    "Authorization": f"Bearer {settings.RESEND_API_KEY}",
                    "Content-Type": "application/json",
                    "Idempotency-Key": str(uuid.uuid4()),
                    "User-Agent": "Auditfletch/1.0",
                },
                method="POST",
            )
            try:
                self._deliver(request)
                sent += 1
            except (OSError, ValueError):
                if not self.fail_silently:
                    raise OSError("Transactional email could not be delivered.") from None
        return sent

    @staticmethod
    def _deliver(request):
        # Retry ambiguous network failures with the same Resend idempotency key.
        try:
            response = urlopen(request, timeout=settings.EMAIL_TIMEOUT)
        except HTTPError:
            raise
        except OSError:
            response = urlopen(request, timeout=settings.EMAIL_TIMEOUT)
        with response as result:
            if not 200 <= result.status < 300:
                raise ValueError("Rejected email")
            receipt = json.loads(result.read(4096))
            if not isinstance(receipt, dict) or not receipt.get("id"):
                raise ValueError("Missing delivery receipt")
