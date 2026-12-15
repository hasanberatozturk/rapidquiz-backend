"""Leaderboard: top 10 per category and a score's rank (docs §4).

Order: more points, then lower total time, then older score, then lower id.
The top list is cached in memory for 10 seconds per instance (docs §7, §12);
a new score clears the local cache so the player sees themselves immediately.
"""

from django.core.cache import cache
from django.db.models import Q

from apps.quiz import constants as C
from apps.quiz.models import Score

CACHE_SECONDS = 10


def _cache_key(category_slug: str) -> str:
    return f"leaderboard:{category_slug}"


def top_scores(category_slug: str, limit: int = C.LEADERBOARD_SIZE) -> list[Score]:
    key = _cache_key(category_slug)
    scores = cache.get(key)
    if scores is None:
        scores = list(
            Score.objects.filter(category__slug=category_slug).order_by(
                "-points", "total_time_ms", "created_at", "id"
            )[:limit]
        )
        cache.set(key, scores, CACHE_SECONDS)
    return scores


def invalidate(category_slug: str) -> None:
    cache.delete(_cache_key(category_slug))


def rank_of(score: Score) -> int:
    same_points = Q(points=score.points)
    same_time = same_points & Q(total_time_ms=score.total_time_ms)
    same_moment = same_time & Q(created_at=score.created_at)
    ahead = Score.objects.filter(category_id=score.category_id).filter(
        Q(points__gt=score.points)
        | (same_points & Q(total_time_ms__lt=score.total_time_ms))
        | (same_time & Q(created_at__lt=score.created_at))
        | (same_moment & Q(id__lt=score.id))
    )
    return ahead.count() + 1
