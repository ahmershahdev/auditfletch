import base64
import hashlib
import logging
import secrets
import time
from datetime import timedelta
from io import BytesIO

import pyotp
import qrcode
from cryptography.fernet import Fernet
from qrcode.image.svg import SvgPathImage

from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.mail import send_mail
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_safe

from .models import AccountSecurity, EmailActivation, PasswordRecovery
from .middleware import rate_count
from .antibot import captcha_context, human_check

User = get_user_model()
logger = logging.getLogger(__name__)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def code_hash(user, purpose, code):
    return salted_hmac("auditfletch.email-code.v1", f"{user.pk}:{purpose}:{user.email}:{user.password}:{code}", algorithm="sha256").hexdigest()


def send_code(user, purpose):
    requested_at = timezone.now()
    model = EmailActivation if purpose == "activate" else PasswordRecovery
    if rate_count(f"email-{purpose}", user.email.lower(), 600) > 4:
        return False
    with transaction.atomic():
        locked = User.objects.select_for_update().get(pk=user.pk)
        if locked.is_active != (purpose == "reset") or locked.email != user.email or locked.password != user.password:
            return False
        old = model.objects.select_for_update().filter(user=locked).first()
        now = timezone.now()
        # Coalesce overlapping resends without holding database locks while contacting Resend.
        if old and (old.issued_at > requested_at or old.delivery_pending_until and old.delivery_pending_until > now):
            return False
        code = f"{secrets.randbelow(1000000):06d}"
        while old and constant_time_compare(old.token_hash, code_hash(locked, purpose, code)):
            code = f"{secrets.randbelow(1000000):06d}"
        challenge, _ = model.objects.update_or_create(user=locked, defaults={
            "token_hash": code_hash(locked, purpose, code), "expires_at": now + timedelta(minutes=10),
            "issued_at": now, "attempts": 0, "delivery_pending_until": now + timedelta(seconds=30),
        })
    subject = "Verify your Auditfletch email" if purpose == "activate" else "Reset your Auditfletch password"
    # A late provider response belongs only to the exact issuance that created it.
    issued = model.objects.filter(
        pk=challenge.pk, token_hash=challenge.token_hash, issued_at=challenge.issued_at,
        delivery_pending_until=challenge.delivery_pending_until,
    )
    try:
        purpose_label = "verify your email" if purpose == "activate" else "reset your password"
        body = (
            f"Your Auditfletch verification code is {code}.\n\n"
            f"Use it to {purpose_label}. Only the newest code works, once, for 10 minutes.\n"
            "Never share your code. If you did not request it, you can ignore this email."
        )
        html = render_to_string("registration/code_email.html", {"code": code, "subject": subject, "purpose_label": purpose_label})
        if send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [locked.email], html_message=html) == 1:
            return issued.update(delivery_pending_until=None) == 1
    except OSError:
        logger.warning("Transactional email delivery failed.")
    issued.update(delivery_pending_until=None, expires_at=timezone.now())
    return False


def send_activation(user):
    return send_code(user, "activate")


def locked_code(user, purpose, code):
    model = EmailActivation if purpose == "activate" else PasswordRecovery
    challenge = model.objects.select_for_update().filter(user=user).first()
    if not challenge or challenge.delivery_pending_until or challenge.expires_at <= timezone.now() or challenge.attempts >= 5:
        return None
    if len(code) != 6 or not code.isascii() or not code.isdecimal() or not constant_time_compare(challenge.token_hash, code_hash(user, purpose, code)):
        challenge.attempts += 1
        challenge.save(update_fields=["attempts"])
        return None
    return challenge


@require_http_methods(["GET", "POST"])
def activate(request, token=None):
    if token:
        return redirect("resend_activation")
    email = request.session.get("verification_email", "")
    error = request.session.pop("delivery_error", None)
    if error:
        return render(request, "registration/resend_activation.html", {**captcha_context("resend", request), "email": email, "error": error}, status=503)
    if request.method == "POST":
        if not human_check(request, "verify_email"):
            error = "Please complete the security check and try again."
        else:
            email = request.POST.get("email", "").strip().lower()[:150]
            code = request.POST.get("code", "").strip()
            if rate_count("verify-email", email, 600) > 15:
                return HttpResponse("Too many verification attempts. Please try again later.", status=429)
            with transaction.atomic():
                user = User.objects.select_for_update().filter(username=email, is_active=False).first()
                activation = locked_code(user, "activate", code) if user else None
                from .models import Suspension
                if activation and not Suspension.objects.filter(member__user=user).exists():
                    user.is_active = True
                    user.save(update_fields=["is_active"])
                    activation.delete()
                    request.session.pop("verification_email", None)
                    messages.success(request, "Email verified. Sign in to your workspace.")
                    return redirect("login")
            error = "Please enter a valid, unused code. Request a new code if it has expired."
    return render(request, "registration/activate.html", {**captcha_context("verify_email", request), "email": email, "error": error}, status=400 if error else 200)


@require_http_methods(["GET", "POST"])
def resend_activation(request):
    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()[:150]
        if not human_check(request, "resend"):
            return render(request, "registration/resend_activation.html", {**captcha_context("resend", request), "email": email, "error": "Please complete the security check."}, status=400)
        user = User.objects.filter(username=email, is_active=False, emailactivation__isnull=False).first()
        if user:
            send_activation(user)
        request.session["verification_email"] = email
        return redirect("activate")
    return render(request, "registration/resend_activation.html", {**captcha_context("resend", request), "email": request.session.get("verification_email", "")})


@require_http_methods(["GET", "POST"])
def password_reset(request):
    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()[:150]
        if not human_check(request, "password_reset"):
            return render(request, "registration/password_reset_form.html", {**captcha_context("password_reset", request), "email": email, "error": "Please complete the security check."}, status=400)
        user = User.objects.filter(username=email, is_active=True).first()
        if user and user.has_usable_password():
            send_code(user, "reset")
        request.session["recovery_email"] = email
        return redirect("password_reset_confirm")
    return render(request, "registration/password_reset_form.html", captcha_context("password_reset", request))


@require_http_methods(["GET", "POST"])
def password_reset_confirm(request, uidb64=None, token=None):
    if uidb64 or token:
        return redirect("password_reset")
    email = request.session.get("recovery_email", "")
    error = None
    form = None
    if request.method == "POST":
        if not human_check(request, "verify_reset"):
            error = "Please complete the security check and try again."
        else:
            email = request.POST.get("email", "").strip().lower()[:150]
            if rate_count("verify-reset", email, 600) > 15:
                return HttpResponse("Too many verification attempts. Please try again later.", status=429)
            with transaction.atomic():
                user = User.objects.select_for_update().filter(username=email, is_active=True).first()
                recovery = locked_code(user, "reset", request.POST.get("code", "").strip()) if user else None
                if recovery:
                    form = SetPasswordForm(user, request.POST)
                    if form.is_valid():
                        form.save()
                        recovery.delete()
                        request.session.pop("recovery_email", None)
                        return redirect("password_reset_complete")
                else:
                    error = "Please enter a valid, unused code. Request a new code if it has expired."
    return render(request, "registration/password_reset_confirm.html", {**captcha_context("verify_reset", request), "email": email, "error": error, "form": form}, status=400 if error or form and form.errors else 200)


def cipher():
    key = hashlib.sha256(("auditfletch.mfa.v1:" + settings.SECRET_KEY).encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def valid_counter(secret, code, last_counter=-1):
    if len(code) != 6 or not code.isascii() or not code.isdecimal():
        return None
    current = int(time.time()) // 30
    otp = pyotp.TOTP(secret)
    for counter in (current - 1, current, current + 1):
        if counter > last_counter and constant_time_compare(otp.at(counter * 30), code):
            return counter
    return None


@transaction.atomic
def consume_code(user, code):
    security = AccountSecurity.objects.select_for_update().filter(user=user).first()
    if not security:
        return False
    normalized = code.strip()
    if len(normalized) > 64:
        return False
    secret = cipher().decrypt(security.encrypted_secret.encode()).decode()
    counter = valid_counter(secret, normalized, security.last_counter)
    if counter is not None:
        security.last_counter = counter
        security.save(update_fields=["last_counter"])
        return True
    fingerprint = digest(normalized)
    if fingerprint in security.recovery_hashes:
        security.recovery_hashes = [item for item in security.recovery_hashes if item != fingerprint]
        security.save(update_fields=["recovery_hashes"])
        return True
    return False


def begin_challenge(request, user, target):
    request.session.cycle_key()
    request.session["mfa_challenge"] = {
        "uid": user.pk, "backend": user.backend, "target": target,
        "expires": int(time.time()) + 300, "auth_hash": user.get_session_auth_hash(),
    }
    return redirect("mfa_challenge")


@require_http_methods(["GET", "POST"])
def challenge(request):
    pending = request.session.get("mfa_challenge")
    if not pending or pending["expires"] < time.time():
        request.session.pop("mfa_challenge", None)
        return redirect("login")
    user = User.objects.filter(pk=pending["uid"], is_active=True).first()
    if not user or not constant_time_compare(user.get_session_auth_hash(), pending["auth_hash"]):
        request.session.pop("mfa_challenge", None)
        return redirect("login")
    if request.method == "POST":
        if rate_count("mfa", str(user.pk), 600) > 10:
            return HttpResponse("Too many verification attempts. Please try again later.", status=429, headers={"Retry-After": "600"})
        if human_check(request, "mfa") and consume_code(user, request.POST.get("code", "")):
            request.session.pop("mfa_challenge", None)
            login(request, user, backend=pending["backend"])
            target = pending["target"]
            if url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
                return redirect(target)
            return redirect("dashboard")
        return render(request, "registration/challenge.html", {**captcha_context("mfa", request), "error": "Invalid or used code. Try another code."}, status=400)
    return render(request, "registration/challenge.html", captcha_context("mfa", request))


@login_required
@require_http_methods(["GET", "POST"])
def account_security(request):
    from .views import workspace_render
    if not request.member:
        raise Http404
    security = AccountSecurity.objects.filter(user=request.user).first()
    pending = request.session.get("mfa_enrollment")
    if pending and pending["expires"] < time.time():
        request.session.pop("mfa_enrollment", None)
        pending = None
    recovery_codes = []
    error = None
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "begin" and not security:
            if request.user.check_password(request.POST.get("password", "")):
                pending = {"secret": pyotp.random_base32(), "expires": int(time.time()) + 600}
                request.session["mfa_enrollment"] = pending
            else:
                error = "Incorrect password."
        elif action == "confirm" and pending and not security:
            counter = valid_counter(pending["secret"], request.POST.get("code", "").strip())
            if counter is None:
                error = "Enter a current code from your authenticator."
            else:
                with transaction.atomic():
                    User.objects.select_for_update().get(pk=request.user.pk)
                    if AccountSecurity.objects.filter(user=request.user).exists():
                        return redirect("account_security")
                    recovery_codes = [secrets.token_urlsafe(18) for _ in range(8)]
                    security = AccountSecurity.objects.create(
                        user=request.user, encrypted_secret=cipher().encrypt(pending["secret"].encode()).decode(),
                        last_counter=counter, recovery_hashes=[digest(code) for code in recovery_codes],
                    )
                request.session.pop("mfa_enrollment", None)
                pending = None
        elif action == "disable" and security:
            if not request.user.check_password(request.POST.get("password", "")):
                error = "Incorrect password."
            elif not consume_code(request.user, request.POST.get("code", "")):
                error = "Invalid or used code."
            else:
                AccountSecurity.objects.filter(user=request.user).delete()
                messages.success(request, "Two-step verification disabled.")
                return redirect("account_security")
        elif action == "cancel":
            request.session.pop("mfa_enrollment", None)
            return redirect("account_security")
    return workspace_render(request, "account_security.html", active="security", security=security, pending=pending, recovery_codes=recovery_codes, error=error)


@login_required
@require_safe
def enrollment_qr(request):
    pending = request.session.get("mfa_enrollment")
    if not pending or pending["expires"] < time.time():
        raise Http404
    uri = pyotp.TOTP(pending["secret"]).provisioning_uri(name=request.user.email, issuer_name="Auditfletch")
    image = qrcode.make(uri, image_factory=SvgPathImage)
    buffer = BytesIO()
    image.save(buffer)
    return HttpResponse(buffer.getvalue(), content_type="image/svg+xml", headers={"Cache-Control": "private, no-store"})
