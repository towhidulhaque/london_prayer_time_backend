"""
Django settings for london_prayer_time_backend.

Key architectural choices:
- Uses SQLite locally (via SQLITE_PATH) and automatically switches to PostgreSQL
  when DATABASE_URL is provided in cloud environments (e.g., Neon, Supabase).
- Uses in-memory caching (LocMemCache) to minimize database reads for repeated
  daily queries.
- Configures drf-spectacular to auto-generate OpenAPI 3.0 / Swagger UI docs.
"""

import os
from pathlib import Path
import urllib.parse

BASE_DIR = Path(__file__).resolve().parent.parent

# Security settings (override DJANGO_SECRET_KEY and DJANGO_DEBUG in production)
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-only-insecure-secret-key-change-in-prod")
DEBUG = os.getenv("DJANGO_DEBUG", "True").lower() == "true"
ALLOWED_HOSTS = os.getenv("DJANGO_ALLOWED_HOSTS", "*").split(",")

# Registered Django apps, DRF, Swagger generator, and the local prayers app
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "prayers",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "prayer_project.urls"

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

WSGI_APPLICATION = "prayer_project.wsgi.application"

# Database configuration: PostgreSQL via DATABASE_URL, otherwise local SQLite
DATABASE_URL = os.getenv("DATABASE_URL", "")
if DATABASE_URL.startswith("postgres://") or DATABASE_URL.startswith("postgresql://"):
    parsed = urllib.parse.urlparse(DATABASE_URL)
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": parsed.path.lstrip("/"),
            "USER": parsed.username,
            "PASSWORD": parsed.password,
            "HOST": parsed.hostname,
            "PORT": parsed.port or 5432,
        }
    }
else:
    sqlite_path = os.getenv("SQLITE_PATH", str(BASE_DIR / "db.sqlite3"))
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": sqlite_path,
        }
    }

# In-memory cache storing day-wise base prayer structures (default TTL: 1 hour)
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "london-prayers-cache",
        "TIMEOUT": int(os.getenv("API_CACHE_TTL_SECONDS", "3600")),
    }
}

AUTH_PASSWORD_VALIDATORS = []

# Canonical timezone for London, Ontario, Canada
LANGUAGE_CODE = "en-us"
TIME_ZONE = os.getenv("TIME_ZONE", "America/Toronto")
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Django REST Framework & OpenAPI schema configuration
REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ],
}

SPECTACULAR_SETTINGS = {
    "TITLE": "London Prayer Time API",
    "DESCRIPTION": (
        "Day-wise prayer and Iqama schedules for mosques in London, Ontario, Canada. "
        "Uses London Muslim Mosque (ID 4) as the common Adhan source, filters out N/A Iqama "
        "entries, marks rows as upcoming (light green) or passed (light red), and extracts "
        "Friday Khutbah/Prayer remarks."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# Location ID 4 corresponds to London Muslim Mosque (common Adhan source)
LONDON_MUSLIM_MOSQUE_ID = int(os.getenv("LONDON_MUSLIM_MOSQUE_ID", "4"))

# Optional secret header (X-Ingest-Key) to protect POST /api/ingest/ when hosted publicly
INGEST_API_KEY = os.getenv("INGEST_API_KEY", "")
