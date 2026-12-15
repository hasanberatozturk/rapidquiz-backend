"""Single error body for the whole API (docs §7).

Every error looks like::

    {"error": {"code": "time_expired", "message": "...", "details": {...}}}

``code`` is stable and meant for clients (mobile works on it), ``message`` is
Turkish and meant for people. ``details`` only appears for validation errors.
"""

from typing import Any

from django.http import JsonResponse
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler


class ApiError(APIException):
    """Base class for domain errors: subclass with status_code, default_code, default_detail."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "bad_request"
    default_detail = "Geçersiz istek."


def error_body(code: str, message: str, details: Any = None) -> dict[str, Any]:
    error: dict[str, Any] = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return {"error": error}


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    response = exception_handler(exc, context)
    if response is None:
        # Unhandled exception: let Django produce a 500 (handled by server_error below).
        return None

    if isinstance(exc, ValidationError):
        response.data = error_body(
            "validation_error", "Gönderilen veriler geçersiz.", details=exc.detail
        )
    elif isinstance(exc, APIException):
        code = exc.get_codes()
        if not isinstance(code, str):
            code = getattr(exc, "default_code", "error")
        response.data = error_body(code, str(exc.detail))
    return response


def not_found(request, exception=None) -> JsonResponse:
    return JsonResponse(error_body("not_found", "Adres bulunamadı."), status=404)


def server_error(request) -> JsonResponse:
    return JsonResponse(error_body("server_error", "Sunucu hatası oluştu."), status=500)
