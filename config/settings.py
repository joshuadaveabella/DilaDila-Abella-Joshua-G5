"""
Django settings for Dila-Dila.

Secrets (SECRET_KEY, DATABASE_URL) are read from a .env file that is NOT
committed to GitHub. See .env.example for the variables you need.
"""

import os
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

# DEBUG is controlled from .env and is OFF unless .env says DEBUG=True.
DEBUG = os.environ.get("DEBUG", "False") == "True"

# The secret key must come from .env; there is no built-in fallback key.
SECRET_KEY = os.environ.get("SECRET_KEY", "").strip()
if not SECRET_KEY or SECRET_KEY.startswith("change-me"):
    raise ImproperlyConfigured("SECRET_KEY is not set. Put a long random value in your .env file.")



def env_list(name, default=""):
    """Read a comma-separated environment variable as a list (blank items are dropped)."""
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")

# Render sets RENDER_EXTERNAL_HOSTNAME (for example dila-dila.onrender.com) for every web service,
# so the deployed domain is allowed automatically and no host name is written in the code.
RENDER_HOST = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip()
if RENDER_HOST:
    if RENDER_HOST not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(RENDER_HOST)
    if f"https://{RENDER_HOST}" not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(f"https://{RENDER_HOST}")

# Security headers and cookies
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
# USE_HTTPS=True on the hosting platform: the site is served over HTTPS behind the platform's proxy.
# It redirects HTTP to HTTPS, trusts the proxy's X-Forwarded-Proto header, sets secure cookies and HSTS.
USE_HTTPS = os.environ.get("USE_HTTPS", "False") == "True"
# SECURE_COOKIES=True alone only marks the cookies secure (older setting, still supported).
SECURE_COOKIES = USE_HTTPS or os.environ.get("SECURE_COOKIES", "False") == "True"
SESSION_COOKIE_SECURE = SECURE_COOKIES
CSRF_COOKIE_SECURE = SECURE_COOKIES
if USE_HTTPS:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", "31536000"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = False
CSRF_FAILURE_VIEW = "accounts.views.csrf_failure"


INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "accounts",
    "library",
    "phrasebook",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # serves the collected static files in production
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"



USE_LOCAL_TEST_DB = os.environ.get("USE_LOCAL_TEST_DB", "False") == "True"

if USE_LOCAL_TEST_DB:
    DATABASE_URL = os.environ.get("LOCAL_TEST_DATABASE_URL", "").strip().strip("\"'")
else:
    DATABASE_URL = os.environ.get("DATABASE_URL", "").strip().strip("\"'")

if not DATABASE_URL:
    raise ImproperlyConfigured(
        "Database URL is not set. Check your .env configuration."
    )

if not DATABASE_URL.startswith(("postgres://", "postgresql://")):
    raise ImproperlyConfigured(
        "DATABASE_URL must start with postgresql://"
    )

DATABASES = {
    "default": dj_database_url.parse(
        DATABASE_URL,
        conn_max_age=600,
        ssl_require=False if USE_LOCAL_TEST_DB else (
            os.environ.get("DB_SSL_REQUIRE", "False") == "True"
        ),
    )
}
# Drop a dead pooled connection instead of failing the next request
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True



AUTH_USER_MODEL = "accounts.User"

LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "accounts:dashboard"
LOGOUT_REDIRECT_URL = "accounts:login"


AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Manila"
USE_I18N = True
USE_TZ = True


STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
# "python manage.py collectstatic" copies every static file here; WhiteNoise serves them in production.
STATIC_ROOT = BASE_DIR / "staticfiles"

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

# Uploaded files (phrase audio, profile photos) are kept in a Supabase Storage bucket when
# SUPABASE_STORAGE_BUCKET is set. Hosts such as Render erase the local disk on every restart, so this
# keeps uploads. Without the variable (local development, tests) files go to the local media/ folder.
SUPABASE_STORAGE_BUCKET = os.environ.get("SUPABASE_STORAGE_BUCKET", "").strip()
if SUPABASE_STORAGE_BUCKET:
    _needed = ["SUPABASE_PROJECT_REF", "SUPABASE_S3_ACCESS_KEY", "SUPABASE_S3_SECRET_KEY", "SUPABASE_S3_REGION"]
    _missing = [name for name in _needed if not os.environ.get(name, "").strip()]
    if _missing:
        raise ImproperlyConfigured("SUPABASE_STORAGE_BUCKET is set but these are missing: " + ", ".join(_missing))
    _ref = os.environ["SUPABASE_PROJECT_REF"].strip()
    STORAGES["default"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": SUPABASE_STORAGE_BUCKET,
            "endpoint_url": f"https://{_ref}.storage.supabase.co/storage/v1/s3",
            "access_key": os.environ["SUPABASE_S3_ACCESS_KEY"].strip(),
            "secret_key": os.environ["SUPABASE_S3_SECRET_KEY"].strip(),
            "region_name": os.environ["SUPABASE_S3_REGION"].strip(),
            # The bucket is public, so files are opened by a plain link (no signed URLs)
            "custom_domain": f"{_ref}.supabase.co/storage/v1/object/public/{SUPABASE_STORAGE_BUCKET}",
            "querystring_auth": False,
            "file_overwrite": False,
            "addressing_style": "path",
            "signature_version": "s3v4",
        },
    }

# Email (password reset). By default the email is printed in the terminal; set EMAIL_BACKEND and the
# EMAIL_* variables in .env to send real email.
EMAIL_BACKEND = os.environ.get("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "True") == "True"
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "Dila-Dila <noreply@dila-dila.local>")
PASSWORD_RESET_TIMEOUT = 60 * 60  # reset links last 1 hour

# Uploaded files (phrase audio, profile photos)
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"
# Reject oversized request bodies early (audio limit is 5 MB; leave room for the form fields)
DATA_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
