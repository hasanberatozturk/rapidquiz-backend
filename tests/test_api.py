"""API contract (docs §7, §8): shapes, auth, errors, throttling, no answer leaks."""

import json
import uuid

import pytest
from django.conf import settings
from django.core.cache import cache
from rest_framework.test import APIClient
from rest_framework.throttling import ScopedRateThrottle

from apps.quiz import constants as C
from apps.quiz.models import Game, GameQuestion
from apps.quiz.services.selection import choice_order
from tests.factories import make_category, make_question

pytestmark = pytest.mark.django_db

API = "/api/v1"


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()


@pytest.fixture
def category():
    category = make_category(slug="python", name="Python", icon="python", color="#3B82F6")
    for difficulty, count in C.POOL_DIFFICULTY_MIX.items():
        for _ in range(count):
            make_question(category, difficulty=difficulty, correct_index=0)
    return category


@pytest.fixture
def client() -> APIClient:
    return APIClient()


def start(client, **body):
    return client.post(f"{API}/games/", {"category": "python", **body}, format="json")


def authed(token: str) -> APIClient:
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Game {token}")
    return c


def correct_slot(game_id, position: int) -> int:
    game = Game.objects.get(pk=game_id)
    gq = GameQuestion.objects.get(game=game, position=position)
    choices = list(gq.question.choices.all())
    order = choice_order(settings.SECRET_KEY, str(game.id), position, [c.id for c in choices])
    return order.index(next(c.id for c in choices if c.is_correct)) + 1


def assert_error(response, status_code: int, code: str):
    assert response.status_code == status_code, response.content
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == code
    assert body["error"]["message"]


# --- Categories ------------------------------------------------------------------------


def test_categories(client, category):
    make_category(slug="gizli", is_active=False)

    response = client.get(f"{API}/categories/")

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": category.id,
            "slug": "python",
            "name": "Python",
            "icon": "python",
            "color": "#3B82F6",
            "question_count": 40,
        }
    ]


def test_categories_count_only_active_questions(client, category):
    category.questions.filter(id=category.questions.first().id).update(is_active=False)

    assert client.get(f"{API}/categories/").json()[0]["question_count"] == 39


# --- Start ----------------------------------------------------------------------------


def test_start_game(client, category):
    response = start(client, client_type="ios")

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {
        "game_id",
        "play_token",
        "total_questions",
        "time_limit_ms",
        "question_ids",
    }
    assert body["total_questions"] == 20
    assert body["time_limit_ms"] == 5000
    assert len(set(body["question_ids"])) == 20
    game = Game.objects.get(pk=body["game_id"])
    assert game.client_type == "ios"
    assert response["Cache-Control"] == "no-store"


def test_start_game_excludes_given_ids(client, category):
    first = start(client).json()["question_ids"]

    second = start(client, exclude_question_ids=first).json()["question_ids"]

    assert set(first).isdisjoint(second)


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"category": ""}, "category"),
        ({"client_type": "desktop"}, "client_type"),
        ({"exclude_question_ids": ["x"]}, "exclude_question_ids"),
        ({"exclude_question_ids": list(range(1, 42))}, "exclude_question_ids"),
    ],
)
def test_start_game_validation(client, category, body, field):
    response = start(client, **body)

    assert_error(response, 400, "validation_error")
    assert field in response.json()["error"]["details"]


def test_start_game_unknown_category(client, category):
    assert_error(start(client, category="cobol"), 404, "category_not_found")


def test_start_game_is_throttled(client, category, monkeypatch):
    monkeypatch.setitem(ScopedRateThrottle.THROTTLE_RATES, "game_start", "2/min")

    assert start(client).status_code == 201
    assert start(client).status_code == 201
    assert_error(start(client), 429, "throttled")


def test_throttle_uses_client_ip_behind_proxy(client, category, monkeypatch, settings):
    monkeypatch.setitem(ScopedRateThrottle.THROTTLE_RATES, "game_start", "1/min")
    from rest_framework.settings import api_settings

    monkeypatch.setattr(api_settings, "NUM_PROXIES", 1)

    def from_ip(ip):
        return client.post(
            f"{API}/games/",
            {"category": "python"},
            format="json",
            HTTP_X_FORWARDED_FOR=ip,
            REMOTE_ADDR="10.0.0.1",
        )

    assert from_ip("1.1.1.1").status_code == 201
    assert from_ip("2.2.2.2").status_code == 201
    assert from_ip("1.1.1.1").status_code == 429


# --- Auth -----------------------------------------------------------------------------


@pytest.mark.parametrize("endpoint", ["current", "result"])
def test_token_is_required(client, category, endpoint):
    game_id = start(client).json()["game_id"]

    response = client.get(f"{API}/games/{game_id}/{endpoint}/")

    assert_error(response, 401, "not_authenticated")
    assert response["WWW-Authenticate"] == "Game"


@pytest.mark.parametrize("header", ["Game", "Game a b", "Bearer abc"])
def test_malformed_authorization(client, category, header):
    game_id = start(client).json()["game_id"]
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=header)

    response = c.get(f"{API}/games/{game_id}/current/")

    assert response.status_code == 401


def test_wrong_token_or_unknown_game_is_404(client, category):
    body = start(client).json()

    assert_error(
        authed("yanlis").get(f"{API}/games/{body['game_id']}/current/"), 404, "game_not_found"
    )
    assert_error(
        authed(body["play_token"]).get(f"{API}/games/{uuid.uuid4()}/current/"),
        404,
        "game_not_found",
    )


def test_token_of_another_game_is_rejected(client, category):
    first = start(client).json()
    second = start(client).json()

    response = authed(first["play_token"]).get(f"{API}/games/{second['game_id']}/current/")

    assert_error(response, 404, "game_not_found")


# --- Play -----------------------------------------------------------------------------


def test_current_question_shape_and_no_answer_leak(client, category):
    body = start(client).json()
    c = authed(body["play_token"])

    response = c.get(f"{API}/games/{body['game_id']}/current/")

    assert response.status_code == 200
    assert response["Cache-Control"] == "no-store"
    data = response.json()
    assert data["finished"] is False
    assert data["position"] == 0
    assert data["total_questions"] == 20
    assert data["time_limit_ms"] == 5000
    assert 4900 <= data["remaining_ms"] <= 5000
    assert set(data["question"]) == {"text", "code_snippet", "choices"}
    assert data["question"]["code_snippet"] is None
    assert [ch["id"] for ch in data["question"]["choices"]] == [1, 2, 3, 4]
    for choice in data["question"]["choices"]:
        assert set(choice) == {"id", "text"}
    assert "correct" not in json.dumps(data).lower()


def test_answer_flow(client, category):
    body = start(client).json()
    c = authed(body["play_token"])
    game_url = f"{API}/games/{body['game_id']}"
    c.get(f"{game_url}/current/")

    slot = correct_slot(body["game_id"], 0)
    response = c.post(f"{game_url}/answer/", {"position": 0, "choice_id": slot}, format="json")

    assert response.status_code == 200
    data = response.json()
    assert data["position"] == 0
    assert data["is_correct"] is True
    assert data["timed_out"] is False
    assert data["correct_choice_id"] == slot
    assert 140 <= data["points"] <= 150
    assert data["total_score"] == data["points"]
    assert data["finished"] is False

    again = c.post(f"{game_url}/answer/", {"position": 0, "choice_id": slot}, format="json")
    assert_error(again, 409, "already_answered")

    ahead = c.post(f"{game_url}/answer/", {"position": 5, "choice_id": 1}, format="json")
    assert_error(ahead, 409, "wrong_position")

    not_served = c.post(f"{game_url}/answer/", {"position": 1, "choice_id": 1}, format="json")
    assert_error(not_served, 409, "question_not_served")


def test_empty_answer_without_choice_id(client, category):
    body = start(client).json()
    c = authed(body["play_token"])
    c.get(f"{API}/games/{body['game_id']}/current/")

    response = c.post(f"{API}/games/{body['game_id']}/answer/", {"position": 0}, format="json")

    assert response.status_code == 200
    assert response.json()["is_correct"] is False


@pytest.mark.parametrize(
    "payload",
    [{}, {"position": -1}, {"position": 20}, {"position": "x"}, {"position": 0, "choice_id": "a"}],
)
def test_answer_validation(client, category, payload):
    body = start(client).json()
    c = authed(body["play_token"])

    response = c.post(f"{API}/games/{body['game_id']}/answer/", payload, format="json")

    assert_error(response, 400, "validation_error")


def test_answer_with_out_of_range_choice(client, category):
    body = start(client).json()
    c = authed(body["play_token"])
    c.get(f"{API}/games/{body['game_id']}/current/")

    response = c.post(
        f"{API}/games/{body['game_id']}/answer/", {"position": 0, "choice_id": 9}, format="json"
    )

    assert_error(response, 400, "invalid_choice")


def play_full_game(c: APIClient, game_id: str) -> dict:
    data = None
    for position in range(C.QUESTIONS_PER_GAME):
        current = c.get(f"{API}/games/{game_id}/current/").json()
        assert current["position"] == position
        data = c.post(
            f"{API}/games/{game_id}/answer/",
            {"position": position, "choice_id": correct_slot(game_id, position)},
            format="json",
        ).json()
    return data


def test_full_game_result_submit_and_leaderboard(client, category, monkeypatch):
    # Answering in a few ms would look like cheating; pretend each took a second.
    from apps.quiz.services import game_flow

    real = game_flow._elapsed_ms
    monkeypatch.setattr(game_flow, "_elapsed_ms", lambda since, now: max(real(since, now), 1000))

    body = start(client).json()
    game_id, c = body["game_id"], authed(body["play_token"])

    last = play_full_game(c, game_id)
    assert last["finished"] is True
    assert last["total_score"] == 20 * 140

    current = c.get(f"{API}/games/{game_id}/current/").json()
    assert current == {
        "finished": True,
        "position": None,
        "total_questions": 20,
        "time_limit_ms": 5000,
        "remaining_ms": None,
        "question": None,
    }

    result = c.get(f"{API}/games/{game_id}/result/").json()
    assert result == {
        "category": "python",
        "status": "finished",
        "total_score": 2800,
        "correct_count": 20,
        "total_questions": 20,
        "total_time_ms": 20_000,
        "avg_time_ms": 1000,
        "can_submit": True,
        "nickname": None,
        "rank": None,
    }

    bad = c.post(f"{API}/games/{game_id}/submit/", {"nickname": "<b>x</b>"}, format="json")
    assert_error(bad, 400, "invalid_nickname")

    submitted = c.post(f"{API}/games/{game_id}/submit/", {"nickname": " Ayşe "}, format="json")
    assert submitted.status_code == 201
    assert submitted.json() == {"rank": 1, "score": 2800, "nickname": "Ayşe"}

    again = c.post(f"{API}/games/{game_id}/submit/", {"nickname": "Ayşe"}, format="json")
    assert_error(again, 409, "already_submitted")

    board = client.get(f"{API}/categories/python/leaderboard/")
    assert board.status_code == 200
    assert board["Cache-Control"] == "public, max-age=10"
    assert board.json() == {
        "category": "python",
        "results": [{"rank": 1, "nickname": "Ayşe", "points": 2800, "correct_count": 20}],
    }


def test_result_before_finish(client, category):
    body = start(client).json()

    response = authed(body["play_token"]).get(f"{API}/games/{body['game_id']}/result/")

    assert_error(response, 409, "game_not_finished")


def test_submit_before_finish(client, category):
    body = start(client).json()

    response = authed(body["play_token"]).post(
        f"{API}/games/{body['game_id']}/submit/", {"nickname": "Ali"}, format="json"
    )

    assert_error(response, 409, "game_not_finished")


def test_submit_is_throttled(client, category, monkeypatch):
    monkeypatch.setitem(ScopedRateThrottle.THROTTLE_RATES, "game_submit", "1/min")
    body = start(client).json()
    c = authed(body["play_token"])
    url = f"{API}/games/{body['game_id']}/submit/"

    assert_error(c.post(url, {"nickname": "Ali"}, format="json"), 409, "game_not_finished")
    assert_error(c.post(url, {"nickname": "Ali"}, format="json"), 429, "throttled")


def test_cheating_speed_is_rejected_at_submit(client, category):
    body = start(client).json()
    game_id, c = body["game_id"], authed(body["play_token"])
    play_full_game(c, game_id)  # real test client answers within milliseconds

    assert c.get(f"{API}/games/{game_id}/result/").json()["can_submit"] is False
    response = c.post(f"{API}/games/{game_id}/submit/", {"nickname": "Bot"}, format="json")
    assert_error(response, 409, "score_rejected")


# --- Leaderboard ----------------------------------------------------------------------


def test_leaderboard_unknown_category(client, category):
    assert_error(client.get(f"{API}/categories/cobol/leaderboard/"), 404, "category_not_found")


def test_empty_leaderboard(client, category):
    assert client.get(f"{API}/categories/python/leaderboard/").json() == {
        "category": "python",
        "results": [],
    }


# --- Schema ---------------------------------------------------------------------------


def test_schema_documents_every_endpoint(client):
    schema = client.get("/api/schema/", HTTP_ACCEPT="application/vnd.oai.openapi+json").json()

    assert set(schema["paths"]) == {
        "/api/v1/categories/",
        "/api/v1/categories/{slug}/leaderboard/",
        "/api/v1/games/",
        "/api/v1/games/{game_id}/current/",
        "/api/v1/games/{game_id}/answer/",
        "/api/v1/games/{game_id}/result/",
        "/api/v1/games/{game_id}/submit/",
    }
    assert "GameToken" in schema["components"]["securitySchemes"]
