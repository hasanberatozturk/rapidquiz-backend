"""Health check that runs before every other middleware.

The platform health checker may call the container over plain HTTP and with a
Host header that is not in ALLOWED_HOSTS. Answering here, before
SecurityMiddleware (HTTPS redirect) and CommonMiddleware (host validation),
keeps ``/api/v1/health/`` reliable without loosening those settings for the
rest of the site.
"""

import logging
from collections.abc import Callable

from django.db import connection
from django.http import HttpRequest, HttpResponse, JsonResponse

logger = logging.getLogger(__name__)

HEALTH_PATH = "/api/v1/health/"


def database_is_up() -> bool:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        logger.exception("Health check: database unreachable")
        return False
    return True


class HealthCheckMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        # Other methods (e.g. a CORS preflight OPTIONS) go through the normal stack.
        if request.path != HEALTH_PATH or request.method not in ("GET", "HEAD"):
            return self.get_response(request)
        if database_is_up():
            response = JsonResponse({"status": "ok", "database": "ok"})
        else:
            response = JsonResponse({"status": "error", "database": "unreachable"}, status=503)
        response["Cache-Control"] = "no-store"
        return response
