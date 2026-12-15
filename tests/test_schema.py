def test_openapi_schema_is_served(client):
    response = client.get("/api/schema/", HTTP_ACCEPT="application/vnd.oai.openapi+json")

    assert response.status_code == 200
    assert response.json()["info"]["title"] == "Rapid Quiz API"


def test_swagger_ui_is_served(client):
    response = client.get("/api/docs/")

    assert response.status_code == 200


def test_admin_lives_at_configured_url(client, settings):
    response = client.get(f"/{settings.ADMIN_URL}")

    assert response.status_code == 302
    assert "login" in response["Location"]
