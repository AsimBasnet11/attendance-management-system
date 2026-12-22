"""
Django settings for the Attendance Management System.

Configuration is driven by environment variables (see .env.example).
"""
from datetime import timedelta
from pathlib import Path
import os

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env_bool(name, default=False):
    return os.getenv(name, str(default)).lower() in ("1", "true", "yes", "on")


def env_int(name, default):
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


DEBUG = env_bool("DJANGO_DEBUG", False)
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "").strip()
_KNOWN_INSECURE_SECRET_KEYS = {
    "dev-only-insecure-secret-key-change-me",
    "replace-with-a-long-random-string",
}
if not DEBUG and (
    len(SECRET_KEY) < 20 or SECRET_KEY in _KNOWN_INSECURE_SECRET_KEYS
):
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY must be set to a long random value when DJANGO_DEBUG=False."
    )
if not SECRET_KEY:
    SECRET_KEY = "dev-only-insecure-secret-key-change-me"
ALLOWED_HOSTS = [
    h.strip()
    for h in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if h.strip()
]
# Render injects RENDER_EXTERNAL_HOSTNAME (e.g. "my-app.onrender.com") on every
# service, so the deployed hostname is always allowed without hard-coding it.
_render_hostname = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip()
if _render_hostname and _render_hostname not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(_render_hostname)
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # third party
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "django_filters",
    # local apps
    "apps.core",
    "apps.accounts",
    "apps.attendance",
    "apps.leaves",
    "apps.projects",
    "apps.worklogs",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    # Serves collected static files (incl. Django admin CSS/JS) in production.
    "whitenoise.middleware.WhiteNoiseMiddleware",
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
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
# The recommended production-grade option is PostgreSQL (docker-compose.yml
# is included). For zero-configuration local use the project falls back to
# SQLite, which comfortably handles the expected 30-35 concurrent users.
DB_ENGINE = os.getenv("DB_ENGINE", "sqlite").lower()

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

if DATABASE_URL:
    # Render (and most PaaS providers) supply the full database URL.
    import dj_database_url

    DATABASES = {
        "default": dj_database_url.parse(DATABASE_URL, conn_max_age=60)
    }
elif DB_ENGINE in ("postgres", "postgresql"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.getenv("POSTGRES_DB", "attendance"),
            "USER": os.getenv("POSTGRES_USER", "attendance"),
            "PASSWORD": os.getenv("POSTGRES_PASSWORD", "attendance"),
            "HOST": os.getenv("POSTGRES_HOST", "127.0.0.1"),
            "PORT": os.getenv("POSTGRES_PORT", "5432"),
            "CONN_MAX_AGE": 60,
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
            "OPTIONS": {"timeout": 20},
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

AUTH_USER_MODEL = "accounts.User"

LANGUAGE_CODE = "en-us"
# Business timezone. It drives "today", date filters and how naive datetimes
# (e.g. a correction typed as 09:58) are interpreted. It MUST match the office's
# local timezone, not the server OS. Nepal (UTC+05:45) is 15 minutes ahead of
# India (UTC+05:30): a mismatch shifts entered times (09:58 becomes 10:13).
# Override per deployment with DJANGO_TIME_ZONE.
TIME_ZONE = os.getenv("DJANGO_TIME_ZONE", "Asia/Kathmandu")
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        # Compressed (and manifest-hashed) files for the production server.
        "BACKEND": (
            "whitenoise.storage.CompressedManifestStaticFilesStorage"
            if not DEBUG
            else "django.contrib.staticfiles.storage.StaticFilesStorage"
        ),
    },
}

# Built React app (frontend/dist). In production Django serves it directly, so
# the frontend and API share one origin/URL. Override with FRONTEND_DIST_DIR.
FRONTEND_DIST_DIR = Path(
    os.getenv("FRONTEND_DIST_DIR", BASE_DIR.parent / "frontend" / "dist")
)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# DRF / JWT
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_FILTER_BACKENDS": (
        "apps.core.filters.StrictDjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "EXCEPTION_HANDLER": "apps.core.exceptions.api_exception_handler",
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=env_int("JWT_ACCESS_MINUTES", 60)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env_int("JWT_REFRESH_DAYS", 7)),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# ---------------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------------
def _normalize_origin(origin):
    # Origins have no path: "https://app.example.com/" must become
    # "https://app.example.com" or the browser's Origin header never matches.
    return origin.strip().rstrip("/")


CORS_ALLOWED_ORIGINS = [
    _normalize_origin(o)
    for o in os.getenv(
        "CORS_ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if o.strip()
]
_render_external_url = _normalize_origin(os.getenv("RENDER_EXTERNAL_URL", ""))
if _render_external_url and _render_external_url not in CORS_ALLOWED_ORIGINS:
    CORS_ALLOWED_ORIGINS.append(_render_external_url)
CORS_ALLOW_CREDENTIALS = True

# Django rejects cross-site POSTs unless the origin is trusted. Only HTTPS
# origins qualify; same-origin production traffic needs none of this, but a
# separately hosted frontend (set CORS_ALLOWED_ORIGINS) then works too.
CSRF_TRUSTED_ORIGINS = [
    o for o in CORS_ALLOWED_ORIGINS if o.startswith("https://")
]

# In local development Vite may pick a different port if 5173 is busy.
# Allow any localhost/127.0.0.1 port so login never breaks from a port drift.
if DEBUG:
    CORS_ALLOWED_ORIGIN_REGEXES = [
        r"^http://localhost:\d+$",
        r"^http://127\.0\.0\.1:\d+$",
    ]

# ---------------------------------------------------------------------------
# Business rules
# ---------------------------------------------------------------------------
ATTENDANCE = {
    "WORK_DAY_MINUTES": env_int("WORK_DAY_MINUTES", 420),       # 7h full day
    "HALF_DAY_MINUTES": env_int("HALF_DAY_MINUTES", 240),       # 4h half day
    "LATE_AFTER": os.getenv("LATE_AFTER", "09:30"),             # informational
    "MONTHLY_FULL_LEAVE": env_int("MONTHLY_FULL_LEAVE", 1),     # 1 full day / month
    "MONTHLY_HALF_LEAVE": env_int("MONTHLY_HALF_LEAVE", 1),     # 1 half day / month
    "MAX_WORKLOG_HOURS": env_int("MAX_WORKLOG_HOURS", 24),
}

# ---------------------------------------------------------------------------
# Security (production only: DEBUG=False)
# ---------------------------------------------------------------------------
if not DEBUG:
    # Render terminates TLS and forwards the original scheme.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_HSTS_SECONDS = env_int("DJANGO_HSTS_SECONDS", 31536000)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool(
        "DJANGO_HSTS_INCLUDE_SUBDOMAINS", True
    )
    X_FRAME_OPTIONS = "DENY"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
