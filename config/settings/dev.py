"""本地开发配置。"""
from .base import *  # noqa: F401,F403

DEBUG = True
ALLOWED_HOSTS = ["*"]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "sitehub-dev",
    }
}

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# 开发环境允许 HTTP cookie
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
