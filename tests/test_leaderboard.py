"""Leaderboard service: top 10, rank, cache (docs §4, §7)."""

from datetime import UTC, datetime, timedelta

import pytest
from django.core.cache import cache

from apps.quiz.models import Score
from apps.quiz.services import leaderboard
from tests.factories import make_category, make_game, make_score

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()


def add(category, nickname, points, total_time_ms, created_at=None):
    score = make_score(
        make_game(category), nickname=nickname, points=points, total_time_ms=total_time_ms
    )
    if created_at:
        Score.objects.filter(pk=score.pk).update(created_at=created_at)
        score.refresh_from_db()
    return score


def test_top_scores_order_and_limit():
    category = make_category(slug="python")
    for i in range(12):
        add(category, f"p{i}", points=1000 + i * 10, total_time_ms=40_000)

    top = leaderboard.top_scores("python")

    assert len(top) == 10
    assert [s.points for s in top] == [1110 - i * 10 for i in range(10)]


def test_other_categories_are_separate():
    add(make_category(slug="python"), "a", 1000, 1)
    add(make_category(slug="sql"), "b", 2000, 1)

    assert [s.nickname for s in leaderboard.top_scores("python")] == ["a"]


def test_rank_tie_breaks():
    category = make_category()
    t = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)
    best = add(category, "best", 2000, 50_000, t)
    fast = add(category, "fast", 1500, 20_000, t)
    old = add(category, "old", 1500, 30_000, t)
    new = add(category, "new", 1500, 30_000, t + timedelta(seconds=1))
    same_moment = add(category, "same", 1500, 30_000, t + timedelta(seconds=1))

    ranks = [leaderboard.rank_of(s) for s in (best, fast, old, new, same_moment)]

    assert ranks == [1, 2, 3, 4, 5]
    top = leaderboard.top_scores(category.slug)
    assert [s.nickname for s in top] == ["best", "fast", "old", "new", "same"]


def test_top_scores_are_cached_until_invalidated():
    category = make_category(slug="python")
    add(category, "a", 1000, 1)
    assert len(leaderboard.top_scores("python")) == 1

    add(category, "b", 900, 1)
    assert len(leaderboard.top_scores("python")) == 1

    leaderboard.invalidate("python")
    assert len(leaderboard.top_scores("python")) == 2
