import pytest
from django.urls import path
from rest_framework import serializers, status
from rest_framework.decorators import api_view
from rest_framework.exceptions import NotFound, Throttled

from apps.core.exceptions import ApiError
from config.urls import urlpatterns as project_urlpatterns


class TimeExpired(ApiError):
    status_code = status.HTTP_410_GONE
    default_code = "time_expired"
    default_detail = "Süre doldu."


class NicknameSerializer(serializers.Serializer):
    nickname = serializers.CharField(min_length=2, max_length=15)


@api_view(["GET"])
def raise_domain_error(request):
    raise TimeExpired()


@api_view(["GET"])
def raise_not_found(request):
    raise NotFound()


@api_view(["GET"])
def raise_throttled(request):
    raise Throttled(wait=30)


@api_view(["POST"])
def validate_nickname(request):
    NicknameSerializer(data=request.data).is_valid(raise_exception=True)


@api_view(["GET"])
def crash(request):
    raise RuntimeError("boom")


urlpatterns = [
    path("t/domain/", raise_domain_error),
    path("t/not-found/", raise_not_found),
    path("t/throttled/", raise_throttled),
    path("t/validate/", validate_nickname),
    path("t/crash/", crash),
    *project_urlpatterns,
]
handler404 = "apps.core.exceptions.not_found"
handler500 = "apps.core.exceptions.server_error"

pytestmark = pytest.mark.urls(__name__)


def assert_error(response, status_code, code):
    assert response.status_code == status_code
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str)
    assert body["error"]["message"]
    return body["error"]


def test_domain_error_uses_its_code(api_client):
    error = assert_error(api_client.get("/t/domain/"), 410, "time_expired")
    assert error["message"] == "Süre doldu."


def test_drf_not_found(api_client):
    assert_error(api_client.get("/t/not-found/"), 404, "not_found")


def test_throttled(api_client):
    assert_error(api_client.get("/t/throttled/"), 429, "throttled")


def test_validation_error_has_details(api_client):
    error = assert_error(
        api_client.post("/t/validate/", {"nickname": "a"}, format="json"),
        400,
        "validation_error",
    )
    assert "nickname" in error["details"]


def test_malformed_json(api_client):
    response = api_client.post("/t/validate/", "{bad", content_type="application/json")
    assert_error(response, 400, "parse_error")


def test_method_not_allowed(api_client):
    assert_error(api_client.post("/t/domain/"), 405, "method_not_allowed")


def test_unknown_url_returns_json_404(api_client):
    assert_error(api_client.get("/api/v1/does-not-exist/"), 404, "not_found")


def test_unhandled_exception_returns_json_500():
    from rest_framework.test import APIClient

    client = APIClient(raise_request_exception=False)
    assert_error(client.get("/t/crash/"), 500, "server_error")
