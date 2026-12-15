"""Local development settings."""

import dj_database_url

from .base import *  # noqa: F403
from .env import env_bool, env_list, env_str

DEBUG = env_bool("DJANGO_DEBUG", default=True)
SECRET_KEY = env_str("DJANGO_SECRET_KEY", default="dev-only-insecure-secret-key-do-not-use-in-prod")
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", default=["localhost", "127.0.0.1", "[::1]"])
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", default=["http://localhost:5173"])

DATABASES = {
    "default": dj_database_url.parse(
        env_str(
            "DATABASE_URL",
            default="postgres://rapidquiz:rapidquiz@localhost:5432/rapidquiz",
        ),
        conn_max_age=60,
    )
}

# The browsable API is handy while developing; production serves JSON only.
REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ],
}
