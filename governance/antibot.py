import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings


def captcha_context(action):
    return {
        "captcha_mode": settings.RECAPTCHA_MODE,
        "captcha_site_key": settings.RECAPTCHA_SITE_KEY,
        "captcha_action": action,
    }


def human_check(request, action):
    if request.POST.get("office_website", "").strip():
        return False
    if settings.RECAPTCHA_MODE == "off":
        return True
    token = request.POST.get("g-recaptcha-response", "")
    if not token or len(token) > 4096:
        return False
    payload = urlencode({"secret": settings.RECAPTCHA_SECRET_KEY, "response": token}).encode()
    verification = Request("https://www.google.com/recaptcha/api/siteverify", data=payload, method="POST")
    try:
        with urlopen(verification, timeout=5) as response:
            result = json.loads(response.read(16384))
    except (OSError, ValueError, TimeoutError):
        return False
    if not isinstance(result, dict):
        return False
    hostname = result.get("hostname")
    if result.get("success") is not True or not isinstance(hostname, str) or hostname.lower() not in settings.RECAPTCHA_HOSTS:
        return False
    if settings.RECAPTCHA_MODE == "v3":
        score = result.get("score")
        return result.get("action") == action and type(score) in (int, float) and settings.RECAPTCHA_MIN_SCORE <= score <= 1
    return True
