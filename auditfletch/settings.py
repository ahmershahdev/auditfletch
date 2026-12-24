import os
import secrets
from pathlib import Path
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
RUNTIME_DIR = BASE_DIR / "runtime"
RUNTIME_DIR.mkdir(exist_ok=True)
DEBUG = os.getenv("DJANGO_DEBUG", "0") == "1"
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY is required in production.")
    key_path = RUNTIME_DIR / "development.key"
    try:
        with key_path.open("x") as key_file:
            key_file.write(secrets.token_urlsafe(64))
    except FileExistsError:
        pass
    SECRET_KEY = key_path.read_text().strip()
if not DEBUG and (len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 5 or SECRET_KEY.startswith("django-insecure-")):
    raise ImproperlyConfigured("Use a strong randomly generated DJANGO_SECRET_KEY.")
SITE_URL = os.getenv("SITE_URL", "https://auditfletch.ahmershah.dev").rstrip("/")
if not DEBUG and (urlsplit(SITE_URL).scheme != "https" or not urlsplit(SITE_URL).hostname):
    raise ImproperlyConfigured("SITE_URL must be an HTTPS origin.")
ALLOWED_HOSTS = [host.strip() for host in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,[::1],auditfletch.ahmershah.dev").split(",") if host.strip()]
CSRF_TRUSTED_ORIGINS = [SITE_URL]
INSTALLED_APPS = [
    "django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions",
    "django.contrib.messages", "django.contrib.staticfiles", "governance",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "governance.middleware.SecurityHeaders",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.gzip.GZipMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "governance.middleware.AccessRevision",
    "governance.middleware.RateLimit",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "governance.middleware.debug_not_found",
]
ROOT_URLCONF = "auditfletch.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
        "governance.context.site",
    ]},
}]
WSGI_APPLICATION = "auditfletch.wsgi.application"
if os.getenv("POSTGRES_HOST"):
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": os.environ["POSTGRES_HOST"],
        "PORT": os.getenv("POSTGRES_PORT", "5432"),
        "NAME": os.environ["POSTGRES_DB"],
        "USER": os.environ["POSTGRES_USER"],
        "PASSWORD": os.environ["POSTGRES_PASSWORD"],
        "CONN_MAX_AGE": 60,
    }}
else:
    if not DEBUG:
        raise ImproperlyConfigured("Configure PostgreSQL for production.")
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "runtime" / "auditfletch.sqlite3",
        "OPTIONS": {"timeout": 20, "transaction_mode": "IMMEDIATE"},
        "TEST": {"NAME": BASE_DIR / "runtime" / "test.sqlite3"},
    }}
redis_url = os.getenv("REDIS_URL")
CACHES = {"default": {
    "BACKEND": "django.core.cache.backends.redis.RedisCache" if redis_url else "django.core.cache.backends.locmem.LocMemCache",
    "LOCATION": redis_url or "auditfletch-local",
    "KEY_PREFIX": "auditfletch",
}}
if not DEBUG and not redis_url:
    raise ImproperlyConfigured("REDIS_URL is required for shared rate limits.")
# Keep Django's existing readers so accounts upgrade on their next successful sign-in.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "runtime" / "static"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
WHITENOISE_USE_FINDERS = DEBUG
WHITENOISE_MANIFEST_STRICT = not DEBUG
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "home"
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 12
SECURE_SSL_REDIRECT = not DEBUG
SECURE_HSTS_SECONDS = 31536000 if not DEBUG else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG
SECURE_HSTS_PRELOAD = not DEBUG and os.getenv("HSTS_PRELOAD", "0") == "1"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
DATA_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FIELDS = 100
CSRF_FAILURE_VIEW = "governance.views.csrf_failure"
REQUIRE_EMAIL_VERIFICATION = not DEBUG or os.getenv("VERIFY_EMAIL", "1") == "1"
LOCAL_EMAIL_BASE_URL = os.getenv("LOCAL_EMAIL_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
EMAIL_HOST = os.getenv("EMAIL_HOST", "")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "1") == "1"
EMAIL_TIMEOUT = 8
EMAIL_FILE_PATH = RUNTIME_DIR / "mailbox"
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "").strip()
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "Auditfletch <no-reply@auditfletch.ahmershah.dev>")
TRUSTED_PROXY_IPS = {value.strip() for value in os.getenv("TRUSTED_PROXY_IPS", "").split(",") if value.strip()}
EMAIL_BACKEND = "governance.mail.ResendBackend" if RESEND_API_KEY else "django.core.mail.backends.filebased.EmailBackend"
if not DEBUG and not RESEND_API_KEY:
    raise ImproperlyConfigured("RESEND_API_KEY is required for production email delivery.")
RECAPTCHA_MODE = os.getenv("RECAPTCHA_MODE", "off").strip().lower()
RECAPTCHA_SITE_KEY = os.getenv("RECAPTCHA_SITE_KEY", "").strip()
RECAPTCHA_SECRET_KEY = os.getenv("RECAPTCHA_SECRET_KEY", "").strip()
RECAPTCHA_V2_SITE_KEY = os.getenv("RECAPTCHA_V2_SITE_KEY", "").strip()
RECAPTCHA_V2_SECRET_KEY = os.getenv("RECAPTCHA_V2_SECRET_KEY", "").strip()
RECAPTCHA_MIN_SCORE = float(os.getenv("RECAPTCHA_MIN_SCORE", "0.5"))
RECAPTCHA_HOSTS = {host.strip().lower() for host in os.getenv("RECAPTCHA_HOSTS", urlsplit(SITE_URL).hostname or "").split(",") if host.strip()}
if RECAPTCHA_MODE not in {"off", "v2", "v3", "adaptive"} or not 0 <= RECAPTCHA_MIN_SCORE <= 1:
    raise ImproperlyConfigured("Invalid reCAPTCHA mode or score.")
if RECAPTCHA_MODE != "off" and not (RECAPTCHA_SITE_KEY and RECAPTCHA_SECRET_KEY):
    raise ImproperlyConfigured("Configured reCAPTCHA requires both keys.")
if RECAPTCHA_MODE == "adaptive" and not (RECAPTCHA_V2_SITE_KEY and RECAPTCHA_V2_SECRET_KEY):
    raise ImproperlyConfigured("Adaptive reCAPTCHA requires a second pair of v2 keys.")
if os.getenv("TRUST_HTTPS_PROXY") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

DISPOSABLE_DOMAINS = {domain.strip().lower() for domain in os.getenv(
    "DISPOSABLE_DOMAINS", "mailinator.com,guerrillamail.com,10minutemail.com,yopmail.com,tempmail.com"
).split(",") if domain.strip()}

EVIDENCE_MODE = os.getenv("EVIDENCE_MODE", "local" if DEBUG else "isolated")
if EVIDENCE_MODE != "isolated" and not (DEBUG and EVIDENCE_MODE == "local"):
    raise ImproperlyConfigured("Enable isolated evidence processing.")
