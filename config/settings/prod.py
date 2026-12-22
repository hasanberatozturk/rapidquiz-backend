"""Production settings (DigitalOcean App Platform, docs §12)."""

import dj_database_url

from .base import *  # noqa: F403
from .env import env_bool, env_int, env_str

DEBUG = env_bool("DJANGO_DEBUG", default=False)
SECRET_KEY = env_str("DJANGO_SECRET_KEY", required=True)

DATABASES = {
    "default": dj_database_url.parse(
        env_str("DATABASE_URL", required=True),
        conn_max_age=60,
        # Off only when the database is on the same private network (deploy/compose.yml).
        ssl_require=env_bool("DATABASE_SSL_REQUIRE", default=True),
    )
}

# TLS is terminated by the platform.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = env_int("SECURE_HSTS_SECONDS", default=31536000)
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

# Set by App Platform; X-Forwarded-For holds its ingress server, not the client.
CLIENT_IP_HEADER = env_str("CLIENT_IP_HEADER", default="HTTP_DO_CONNECTING_IP")

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
