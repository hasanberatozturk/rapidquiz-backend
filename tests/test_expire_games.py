from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.quiz import constants as C
from apps.quiz.models import Game, GameStatus
from tests.factories import make_category, make_game

pytestmark = pytest.mark.django_db


def test_expire_games_marks_only_stale_unfinished_games():
    category = make_category()
    old = timezone.now() - C.GAME_TTL - timedelta(minutes=1)
    games = {
        "old_started": make_game(category, status=GameStatus.STARTED),
        "old_in_progress": make_game(category, status=GameStatus.IN_PROGRESS),
        "old_finished": make_game(category, status=GameStatus.FINISHED),
        "old_submitted": make_game(category, status=GameStatus.SUBMITTED),
        "fresh": make_game(category, status=GameStatus.IN_PROGRESS),
    }
    Game.objects.exclude(pk=games["fresh"].pk).update(started_at=old)
    out = StringIO()

    call_command("expire_games", stdout=out)

    status = {name: Game.objects.get(pk=g.pk).status for name, g in games.items()}
    assert status == {
        "old_started": "expired",
        "old_in_progress": "expired",
        "old_finished": "finished",
        "old_submitted": "submitted",
        "fresh": "in_progress",
    }
    assert out.getvalue().startswith("2 ")
