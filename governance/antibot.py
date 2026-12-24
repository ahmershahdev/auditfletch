import json
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings


def challenge_mode(request, action):
    if settings.RECAPTCHA_MODE != "adaptive":
        return settings.RECAPTCHA_MODE
    return "v2" if request.session.get(f"checkbox:{action}", 0) > time.time() else "v3"


def captcha_context(action, request):
    mode = challenge_mode(request, action)
    key = settings.RECAPTCHA_SITE_KEY
    if settings.RECAPTCHA_MODE == "adaptive" and mode == "v2":
        key = settings.RECAPTCHA_V2_SITE_KEY
    return {"captcha_mode": mode, "captcha_site_key": key, "captcha_action": action}


def human_check(request, action):
    if any(value.strip() for value in request.POST.getlist("office_website")):
        return False
    mode = challenge_mode(request, action)
    if mode == "off":
        return True
    token = request.POST.get("g-recaptcha-response", "").strip()
    if not token or len(token) > 4096:
        return False

    secret = settings.RECAPTCHA_SECRET_KEY
    if settings.RECAPTCHA_MODE == "adaptive" and mode == "v2":
        secret = settings.RECAPTCHA_V2_SECRET_KEY
    verification = Request(
        "https://www.google.com/recaptcha/api/siteverify",
        data=urlencode({"secret": secret, "response": token}).encode(),
        method="POST",
    )
    try:
        with urlopen(verification, timeout=5) as response:
            result = json.loads(response.read(16384))
    except (OSError, ValueError):
        return False
    if not isinstance(result, dict) or result.get("success") is not True:
        return False
    hostname = result.get("hostname")
    if not isinstance(hostname, str) or hostname.lower() not in settings.RECAPTCHA_HOSTS:
        return False
    if mode == "v2":
        if settings.RECAPTCHA_MODE == "adaptive":
            request.session.pop(f"checkbox:{action}")
        return True

    score = result.get("score")
    if result.get("action") != action or type(score) not in (int, float) or not 0 <= score <= 1:
        return False
    if score < settings.RECAPTCHA_MIN_SCORE:
        if settings.RECAPTCHA_MODE == "adaptive":
            request.session[f"checkbox:{action}"] = time.time() + 120
        return False
    return True
