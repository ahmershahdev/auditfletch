import hashlib
import ipaddress
import secrets

from django.conf import settings
from django.contrib.auth import logout
from django.core.cache import cache
from django.http import HttpResponse, HttpResponseNotFound, JsonResponse
from django.shortcuts import render


def debug_not_found(get_response):
    from .views import not_found

    def middleware(request):
        response = get_response(request)
        # Django skips handler404 in debug mode for both unmatched routes and Http404.
        if settings.DEBUG and isinstance(response, HttpResponseNotFound):
            return not_found(request, exception=None)
        return response

    return middleware


def rate_count(namespace, identity, duration):
    digest = hashlib.sha256(identity.encode()).hexdigest()
    key = f"rate:{namespace}:{digest}"
    cache.add(key, 0, timeout=duration)
    try:
        return cache.incr(key)
    except ValueError:
        cache.add(key, 0, timeout=duration)
        return cache.incr(key)


class SecurityHeaders:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.csp_nonce = secrets.token_urlsafe(24)
        response = self.get_response(request)
        policy = (
            "default-src 'none'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; "
            f"script-src 'self' 'nonce-{request.csp_nonce}'; style-src 'self'; "
            "img-src 'self' data:; font-src 'self'; connect-src 'self'; form-action 'self'; "
            "manifest-src 'self'"
        )
        if settings.RECAPTCHA_MODE != "off" and request.path.startswith("/account/"):
            policy = policy.replace("script-src 'self'", "script-src 'self' https://www.google.com/recaptcha/ https://www.gstatic.com/recaptcha/").replace("connect-src 'self'", "connect-src 'self' https://www.google.com/recaptcha/")
            policy += "; frame-src https://www.google.com/recaptcha/ https://recaptcha.google.com/recaptcha/"
        response["Content-Security-Policy"] = policy + ("; upgrade-insecure-requests" if request.is_secure() else "")
        response["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=()"
        response["Cross-Origin-Opener-Policy"] = "same-origin"
        response["Cross-Origin-Resource-Policy"] = "same-origin"
        if not request.path.startswith("/static/"):
            response["Cache-Control"] = "private, no-store" if response.get("Content-Type", "").startswith("text/html") or request.path.startswith("/workspace/") else response.get("Cache-Control", "no-store")
            if request.path.startswith(("/workspace/", "/account/")):
                response["X-Robots-Tag"] = "noindex, nofollow"
        return response


def pause_response(request, seconds):
    wait = (seconds + 59) // 60
    detail = f"Too many requests. Try again in {wait} minute{'s' if wait != 1 else ''}."
    if request.path.startswith("/workspace/api/"):
        response = JsonResponse({"error": detail}, status=429)
    else:
        response = render(request, "error.html", {
            "code": 429, "heading": "Please pause", "detail": detail,
            "back_to_login": request.path.startswith("/account/"),
        }, status=429)
    response["Retry-After"] = str(seconds)
    response["Cache-Control"] = "private, no-store"
    return response


class RateLimit:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            size = int(request.META.get("CONTENT_LENGTH") or 0)
        except ValueError:
            return HttpResponse("Invalid request size.", status=400)
        if size > 2 * 1024 * 1024:
            return HttpResponse("Request is too large.", status=413)
        if request.path == "/health/":
            return self.get_response(request)
        write = request.method not in ("GET", "HEAD", "OPTIONS")
        auth = write and request.path.startswith("/account/")
        identity = request.META.get("REMOTE_ADDR", "unknown")
        if identity in settings.TRUSTED_PROXY_IPS:
            try:
                identity = str(ipaddress.ip_address(request.META.get("HTTP_X_REAL_IP", "")))
            except ValueError:
                pass
        limits = [("auth" if auth else "traffic", identity, 10 if auth else 300)]
        if write and request.user.is_authenticated and not auth:
            limits.append(("write", f"user:{request.user.pk}", 60))
        for namespace, identity, limit in limits:
            count = rate_count(namespace, identity, 60)
            if count > limit:
                return pause_response(request, 60)
        return self.get_response(request)


class AccessRevision:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            from .models import Membership
            member = Membership.objects.filter(user=request.user).select_related("organization", "user").first()
            if member and request.session.get("access_revision") != member.access_revision:
                logout(request)
                request.member = None
            else:
                request.member = member
        return self.get_response(request)
