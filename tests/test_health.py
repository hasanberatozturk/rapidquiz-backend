from unittest import mock

import pytest

HEALTH_URL = "/api/v1/health/"


@pytest.mark.django_db
def test_health_ok(client):
    response = client.get(HEALTH_URL)

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}
    assert response["Cache-Control"] == "no-store"


@pytest.mark.django_db
def test_health_ignores_unknown_host(client):
    # The platform health checker may use the container IP as Host.
    response = client.get(HEALTH_URL, HTTP_HOST="10.0.0.7:8080")

    assert response.status_code == 200


@pytest.mark.django_db
def test_health_skips_https_redirect(client, settings):
    settings.SECURE_SSL_REDIRECT = True

    response = client.get(HEALTH_URL)

    assert response.status_code == 200


def test_health_reports_database_down(client):
    with mock.patch("apps.core.middleware.database_is_up", return_value=False):
        response = client.get(HEALTH_URL)

    assert response.status_code == 503
    assert response.json()["database"] == "unreachable"


def test_health_only_answers_get(client):
    # Other methods fall through to the normal stack (no route there -> JSON 404).
    response = client.post(HEALTH_URL)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_health_allows_cors_preflight(client):
    response = client.options(
        HEALTH_URL,
        HTTP_ORIGIN="http://localhost:5173",
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="GET",
    )

    assert response.status_code == 200
    assert response["Access-Control-Allow-Origin"] == "http://localhost:5173"
