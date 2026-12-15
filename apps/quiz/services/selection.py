"""Choosing a game's 20 questions and ordering choices (docs §2). Pure functions."""

import hashlib
import hmac
import random
from collections.abc import Iterable, Sequence

from apps.quiz import constants as C


def select_questions(
    pool: Iterable[tuple[int, int]],
    exclude_ids: Iterable[int],
    rng: random.Random,
    *,
    count: int = C.QUESTIONS_PER_GAME,
    mix: dict[int, int] = C.GAME_DIFFICULTY_MIX,
) -> list[int] | None:
    """Pick ``count`` question ids from ``pool`` (``(id, difficulty)`` pairs).

    Aims for the difficulty mix (7 easy / 8 medium / 5 hard) and prefers questions
    not in ``exclude_ids`` (the client's previous game). Falls back to excluded
    questions, then to other difficulties, so a game can always start while the
    pool holds ``count`` questions. Returns ``None`` when it does not. The result
    is shuffled, so difficulties are mixed through the game.
    """
    pool = list(pool)
    if len(pool) < count:
        return None
    excluded = set(exclude_ids)

    def fresh_first(ids: list[int]) -> list[int]:
        fresh = [i for i in ids if i not in excluded]
        stale = [i for i in ids if i in excluded]
        rng.shuffle(fresh)
        rng.shuffle(stale)
        return fresh + stale

    chosen: list[int] = []
    for difficulty, wanted in mix.items():
        ids = [qid for qid, level in pool if level == difficulty]
        chosen.extend(fresh_first(ids)[:wanted])

    if len(chosen) < count:
        taken = set(chosen)
        rest = fresh_first([qid for qid, _ in pool if qid not in taken])
        chosen.extend(rest[: count - len(chosen)])

    rng.shuffle(chosen)
    return chosen[:count]


def choice_order(secret: str, game_id: str, position: int, choice_ids: Sequence[int]) -> list[int]:
    """Display order of a question's choices in one game.

    Deterministic, so a page refresh shows the same order, but keyed with the
    server secret, so the order (and which slot is correct) cannot be predicted
    from the public game id. Input order is normalised first.
    """
    key = hmac.new(secret.encode(), f"{game_id}:{position}".encode(), hashlib.sha256).digest()
    ordered = sorted(choice_ids)
    random.Random(key).shuffle(ordered)  # noqa: S311 - not for crypto; keyed by HMAC
    return ordered
