"""
Django settings for the Momayz backend.

Every secret or environment-specific value is read from environment variables
(see ``.env.example``). The defaults give a working local setup with SQLite,
an in-memory channel layer and Celery tasks that run inline, so the project
starts and the tests pass without Postgres or Redis.
"""

import datetime
import os
from pathlib import Path

from django.core.management.utils import get_random_secret_key


def env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


BASE_DIR = Path(__file__).resolve().parent.parent

# --------------------------------------------------------------------------- #
# Core
# --------------------------------------------------------------------------- #
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or get_random_secret_key()
DEBUG = env_bool("DJANGO_DEBUG", default=True)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "*")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")

# The service runs in Egypt only. Datetimes are stored as naive Cairo time.
TIME_ZONE = "Africa/Cairo"
USE_TZ = False
LANGUAGE_CODE = "en-us"
USE_I18N = True

AUTH_USER_MODEL = "users.User"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
ROOT_URLCONF = "project.urls"
WSGI_APPLICATION = "project.wsgi.application"
ASGI_APPLICATION = "project.asgi.application"
SITE_ID = 1

INSTALLED_APPS = [
    # ASGI server and real-time
    "daphne",
    "channels",
    # Background jobs
    "django_celery_results",
    "django_celery_beat",
    # Django
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sites",
    # REST API and authentication
    "rest_framework",
    "rest_framework.authtoken",
    "dj_rest_auth",
    "dj_rest_auth.registration",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    # Momayz apps
    "settings",
    "users",
    "locations",
    "otp",
    "flights",
    "flightsInfo",
    "reservations",
    "chat",
    "payment",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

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

# --------------------------------------------------------------------------- #
# Database: PostgreSQL when POSTGRES_DB is set, SQLite otherwise
# --------------------------------------------------------------------------- #
if os.environ.get("POSTGRES_DB"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ["POSTGRES_DB"],
            "USER": os.environ.get("POSTGRES_USER", "postgres"),
            "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
            "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
            "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

# --------------------------------------------------------------------------- #
# Redis: channel layer for WebSockets, broker for Celery
# --------------------------------------------------------------------------- #
REDIS_URL = os.environ.get("REDIS_URL")

if REDIS_URL:
    CHANNEL_LAYERS = {
        "default": {
            "BACKEND": "channels_redis.core.RedisChannelLayer",
            "CONFIG": {"hosts": [REDIS_URL]},
        }
    }
else:
    CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}

CELERY_BROKER_URL = REDIS_URL or "memory://"
CELERY_RESULT_BACKEND = "django-db"
CELERY_TIMEZONE = TIME_ZONE
CELERY_ENABLE_UTC = False
CELERY_ACCEPT_CONTENT = ["application/json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
# Without a broker, run tasks inline so local development and tests just work.
CELERY_TASK_ALWAYS_EAGER = not REDIS_URL

# --------------------------------------------------------------------------- #
# Authentication: phone number + password, JWT for the mobile app
# --------------------------------------------------------------------------- #
AUTHENTICATION_BACKENDS = [
    "allauth.account.auth_backends.AuthenticationBackend",
    "django.contrib.auth.backends.ModelBackend",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

ACCOUNT_AUTHENTICATION_METHOD = "username"
ACCOUNT_EMAIL_REQUIRED = False
ACCOUNT_UNIQUE_EMAIL = True
ACCOUNT_CONFIRM_EMAIL_ON_GET = False
ACCOUNT_EMAIL_VERIFICATION = "none"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
}

SIMPLE_JWT = {
    "USER_ID_FIELD": "username",
    "ACCESS_TOKEN_LIFETIME": datetime.timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": datetime.timedelta(days=10),
    "ROTATE_REFRESH_TOKENS": True,
}

REST_AUTH = {
    "USER_DETAILS_SERIALIZER": "users.serializers.ProfileSerializer",
    "REGISTER_SERIALIZER": "users.serializers.UserRegisterSerializer",
    "USE_JWT": True,
    "JWT_AUTH_COOKIE": "momayz-access",
    "JWT_AUTH_REFRESH_COOKIE": "momayz-refresh",
    "JWT_AUTH_HTTPONLY": False,
}

# --------------------------------------------------------------------------- #
# Third-party integrations
# --------------------------------------------------------------------------- #
# Paymob: secret used to verify the HMAC signature on transaction callbacks.
PAYMOB_HMAC_SECRET = os.environ.get("PAYMOB_HMAC_SECRET", "")

# Firebase Cloud Messaging: server key for push notifications.
FCM_SERVER_KEY = os.environ.get("FCM_SERVER_KEY", "")

# SMS Misr: OTP delivery. When these are empty, OTPs are only logged.
SMS_MISR = {
    "ENVIRONMENT": os.environ.get("SMS_MISR_ENVIRONMENT", "1"),  # 1 = live, 2 = test
    "USERNAME": os.environ.get("SMS_MISR_USERNAME", ""),
    "PASSWORD": os.environ.get("SMS_MISR_PASSWORD", ""),
    "SENDER": os.environ.get("SMS_MISR_SENDER", ""),
    "TEMPLATE": os.environ.get("SMS_MISR_TEMPLATE", ""),
}

# A fixed OTP for demos and local development. Never set this in production.
OTP_DEMO_CODE = os.environ.get("OTP_DEMO_CODE", "")

# --------------------------------------------------------------------------- #
# Static files
# --------------------------------------------------------------------------- #
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": os.environ.get("LOG_LEVEL", "INFO")},
}
