"""
Django settings for config project.
Production-ready configuration with Type Hints and Security Hardening.
"""

import os
import secrets
import sys
from pathlib import Path
from typing import Any, Dict

import environ
from django.core.exceptions import ImproperlyConfigured

# -----------------------------------------------------------------------------
# Initialization & Paths
# -----------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent
sys.path.insert(0, str(BASE_DIR / "apps"))

# Инициализация Environ
env = environ.Env()


def load_env_file() -> None:
    """
    Load environment variables with explicit priority:
    1. System ENV (Docker/Kubernetes) - highest priority
    2. Explicit ENV_PATH
    3. Project Root .env
    4. Backend Root .env
    """
    custom_env_path = os.getenv("ENV_PATH")
    if custom_env_path and os.path.exists(custom_env_path):
        environ.Env.read_env(custom_env_path)
        return

    # Проверка стандартных путей
    for env_path in [PROJECT_ROOT / ".env", BASE_DIR / ".env"]:
        if env_path.exists():
            environ.Env.read_env(str(env_path))
            return


load_env_file()

# -----------------------------------------------------------------------------
#  Security Core - Fail Fast
# -----------------------------------------------------------------------------

DEBUG = env.bool("DJANGO_DEBUG", default=False)

SECRET_KEY = env("DJANGO_SECRET_KEY", default=None)

if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = secrets.token_urlsafe(50)
    else:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY must be set in production environment!"
        )

ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=[])

if not ALLOWED_HOSTS:
    if DEBUG:
        ALLOWED_HOSTS = ["localhost", "127.0.0.1", "0.0.0.0", "[::1]"]
    else:
        raise ImproperlyConfigured(
            "DJANGO_ALLOWED_HOSTS must be set in production environment!"
        )

if not DEBUG:
    SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000  # 1 year
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

# -----------------------------------------------------------------------------
# Приложения
# -----------------------------------------------------------------------------

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "django_filters",
    "tasks",
    "users",
    "oauth2_provider",
]

if env.bool("ENABLE_HEALTH_CHECKS", default=False):
    INSTALLED_APPS += ["health_check", "health_check.db", "health_check.cache"]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "oauth2_provider.middleware.OAuth2TokenMiddleware",
]

# --Настройки OAuth2--
OAUTH2_PROVIDER = {
    "SCOPES": {
        "read": "Read scope",
        "write": "Write scope",
        "bot": "Access for bot",
    },
    "ACCESS_TOKEN_EXPIRE_SECONDS": 3600,  # 1 час
    "REFRESH_TOKEN_EXPIRE_SECONDS": 86400,  # 24 часа
    "PKCE_REQUIRED": True,
    "ALLOWED_REDIRECT_URI_SCHEMES": ["http", "https", "tg"],
}

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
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

# -----------------------------------------------------------------------------
# Database
# -----------------------------------------------------------------------------

DATABASES = {
    "default": env.db(
        "DATABASE_URL", default="postgres://postgres:postgres@db:5432/todo_db"
    )
}

if not DEBUG:
    DATABASES["default"]["CONN_MAX_AGE"] = env.int("CONN_MAX_AGE", default=60)
    DATABASES["default"]["OPTIONS"] = {
        "connect_timeout": 10,
        "keepalives": 1,
        "keepalives_idle": 30,
        "keepalives_interval": 10,
        "keepalives_count": 5,
    }

# -----------------------------------------------------------------------------
# Password validation
# -----------------------------------------------------------------------------

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",  # noqa
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

# -----------------------------------------------------------------------------
#  Интернационализация и Время
# -----------------------------------------------------------------------------

LANGUAGE_CODE = "ru-ru"
LANGUAGES = [
    ("ru", "Russian"),
    ("en", "English"),
]

TIME_ZONE = "America/Adak"
USE_I18N = True
USE_TZ = True

# -----------------------------------------------------------------------------
#  Celery Configuration
# -----------------------------------------------------------------------------

CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="redis://redis:6379/0")
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", default="redis://redis:6379/0")
CELERY_TIMEZONE = TIME_ZONE
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TASK_ACKS_LATE = True

if not DEBUG:
    CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="rediss://redis:6379/0")
    CELERY_RESULT_BACKEND = env(
        "CELERY_RESULT_BACKEND", default="rediss://redis:6379/0"
    )
    CELERY_WORKER_PREFETCH_MULTIPLIER = 1
    CELERY_WORKER_MAX_TASKS_PER_CHILD = 1000
    CELERY_WORKER_MAX_MEMORY_PER_CHILD = 250000

# -----------------------------------------------------------------------------
#  Django REST Framework (API)
# -----------------------------------------------------------------------------

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.LimitOffsetPagination",
    "PAGE_SIZE": 100,
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "oauth2_provider.contrib.rest_framework.OAuth2Authentication",
        "users.authentication.TelegramAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_RENDERER_CLASSES": (
        "rest_framework.renderers.JSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ),
}

if not DEBUG:
    REST_FRAMEWORK["DEFAULT_THROTTLE_CLASSES"] = [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ]
    REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {
        "anon": "100/day",
        "user": "1000/day",
    }

AUTHENTICATION_BACKENDS = (
    "oauth2_provider.backends.OAuth2Backend",
    "django.contrib.auth.backends.ModelBackend",
)

# -----------------------------------------------------------------------------
#  Кэш
# -----------------------------------------------------------------------------

REDIS_CACHE_URL = env("REDIS_CACHE_URL", default=None)
if REDIS_CACHE_URL:
    CACHES = {
        "default": {
            "BACKEND": "django_redis.cache.RedisCache",
            "LOCATION": REDIS_CACHE_URL,
            "OPTIONS": {
                "CLIENT_CLASS": "django_redis.client.DefaultClient",
                "COMPRESSOR": "django_redis.compressors.zlib.ZlibCompressor",
            },
            "KEY_PREFIX": "django_cache",
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "unique-snowflake",
        }
    }

if not DEBUG and REDIS_CACHE_URL:
    SESSION_ENGINE = "django.contrib.sessions.backends.cache"
    SESSION_CACHE_ALIAS = "default"

# -----------------------------------------------------------------------------
#  Статические и Медиа файлы
# -----------------------------------------------------------------------------

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_STORAGE = "whitenoise.storage.CompressedManifestStaticFilesStorage"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# -----------------------------------------------------------------------------
# Authentication & Redirects
# -----------------------------------------------------------------------------

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "task_list"
LOGOUT_REDIRECT_URL = "login"

# -----------------------------------------------------------------------------
# Telegram Bot Configuration
# -----------------------------------------------------------------------------

TELEGRAM_BOT_NAME = os.getenv("TELEGRAM_BOT_NAME", "read_workbot")
_RAW_BOT_TOKEN = env("BOT_TOKEN", default="")

if not DEBUG and _RAW_BOT_TOKEN:
    if _RAW_BOT_TOKEN.startswith("gAAAAA"):
        # Импортируем SecretManager, чтобы избежать циклических импортов
        try:
            from .security import SecretManager

            TELEGRAM_BOT_TOKEN = SecretManager.decrypt_bot_token(_RAW_BOT_TOKEN)
        except ImportError:
            # Fallback если файл security.py не найден или ошибка импорта
            raise ImproperlyConfigured(
                "security.py module required for encrypted tokens"
            )
        except Exception as e:
            raise ImproperlyConfigured(f"Failed to decrypt BOT_TOKEN: {e}")
    else:
        print("⚠️ WARNING: BOT_TOKEN is not encrypted in production!")
        TELEGRAM_BOT_TOKEN = _RAW_BOT_TOKEN
else:
    TELEGRAM_BOT_TOKEN = _RAW_BOT_TOKEN

if TELEGRAM_BOT_TOKEN:
    parts = TELEGRAM_BOT_TOKEN.split(":")
    if len(parts) != 2 or not parts[0].isdigit() or len(parts[1]) < 30:
        raise ImproperlyConfigured("Invalid Telegram Bot Token format!")

# -----------------------------------------------------------------------------
# Logging Configuration - Production Ready
# -----------------------------------------------------------------------------

LOGGING: Dict[str, Any] = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "{levelname} {asctime} {module} {process:d} {thread:d} {message}",
            "style": "{",
        },
        "json": {
            "()": "pythonjsonlogger.jsonlogger.JsonFormatter",
            "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose" if DEBUG else "json",
        },
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "django.request": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": False,
        },
        "oauth2_provider": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
        "telegram": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
}

if not DEBUG:
    LOGGING["handlers"]["file"] = {
        "class": "logging.handlers.RotatingFileHandler",
        "filename": BASE_DIR / "logs" / "django.log",
        "maxBytes": 10_485_760,
        "backupCount": 5,
        "formatter": "json",
        "level": "WARNING",
    }
    LOGGING["root"]["handlers"].append("file")
    LOGGING["loggers"]["django"]["handlers"].append("file")

# -----------------------------------------------------------------------------
# Additional Production Settings
# -----------------------------------------------------------------------------

EMAIL_BACKEND = env(
    "EMAIL_BACKEND",
    default=(
        "django.core.mail.backends.console.EmailBackend"
        if DEBUG
        else "django.core.mail.backends.smtp.EmailBackend"
    ),
)

if not DEBUG:
    EMAIL_HOST = env("EMAIL_HOST", default="smtp.gmail.com")
    EMAIL_PORT = env.int("EMAIL_PORT", default=587)
    EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
    EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
    EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
    DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="webmaster@localhost")

if env.bool("ENABLE_SENTRY", default=False) and not DEBUG:
    import sentry_sdk
    from sentry_sdk.integrations.django import DjangoIntegration

    sentry_sdk.init(
        dsn=env("SENTRY_DSN"),
        integrations=[DjangoIntegration()],
        traces_sample_rate=env.float("SENTRY_TRACES_SAMPLE_RATE", default=0.1),
        send_default_pii=env.bool("SENTRY_SEND_DEFAULT_PII", default=False),
    )

if env.bool("ENABLE_HEALTH_CHECKS", default=True):
    INSTALLED_APPS.extend(
        [
            "health_check.contrib.redis",
        ]
    )

# -----------------------------------------------------------------------------
# Final Validation
# -----------------------------------------------------------------------------

if not DEBUG:
    if len(SECRET_KEY) < 50:
        raise ImproperlyConfigured(
            "SECRET_KEY must be at least 50 characters in production"
        )
    if CELERY_BROKER_URL.startswith("redis://") and not CELERY_BROKER_URL.startswith(
        "rediss://"
    ):
        print("⚠️  WARNING: Celery using Redis without SSL in production!")
    if not OAUTH2_PROVIDER.get("PKCE_REQUIRED"):
        raise ImproperlyConfigured("PKCE must be required for OAuth2 in production")

if DEBUG and env("DJANGO_ENVIRONMENT", default="development") == "production":
    raise ImproperlyConfigured("DEBUG must be False in production!")

# -----------------------------------------------------------------------------
# Type hints экспорта для mypy
# -----------------------------------------------------------------------------

__all__ = [
    "DEBUG",
    "SECRET_KEY",
    "ALLOWED_HOSTS",
    "INSTALLED_APPS",
    "MIDDLEWARE",
    "ROOT_URLCONF",
    "TEMPLATES",
    "WSGI_APPLICATION",
    "DATABASES",
    "AUTH_PASSWORD_VALIDATORS",
    "LANGUAGE_CODE",
    "TIME_ZONE",
    "USE_I18N",
    "USE_TZ",
    "STATIC_URL",
    "STATIC_ROOT",
    "MEDIA_URL",
    "MEDIA_ROOT",
    "CELERY_BROKER_URL",
    "CELERY_RESULT_BACKEND",
    "OAUTH2_PROVIDER",
    "LOGGING",
    "TELEGRAM_BOT_TOKEN",
]
