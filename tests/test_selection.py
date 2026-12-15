"""Question selection and choice order (docs §2)."""

import random
from collections import Counter

import pytest

from apps.quiz import constants as C
from apps.quiz.services.selection import choice_order, select_questions


def make_pool(easy=14, medium=16, hard=10):
    pool, next_id = [], 1
    for difficulty, count in ((1, easy), (2, medium), (3, hard)):
        for _ in range(count):
            pool.append((next_id, difficulty))
            next_id += 1
    return pool


def difficulty_mix(pool, ids):
    level = dict(pool)
    return dict(Counter(level[i] for i in ids))


@pytest.mark.parametrize("seed", range(20))
def test_twenty_unique_questions_with_target_mix(seed):
    pool = make_pool()

    ids = select_questions(pool, [], random.Random(seed))

    assert len(ids) == C.QUESTIONS_PER_GAME
    assert len(set(ids)) == len(ids)
    assert difficulty_mix(pool, ids) == C.GAME_DIFFICULTY_MIX


@pytest.mark.parametrize("seed", range(20))
def test_consecutive_games_never_repeat_a_question(seed):
    pool = make_pool()
    rng = random.Random(seed)

    first = select_questions(pool, [], rng)
    second = select_questions(pool, first, rng)

    assert set(first).isdisjoint(second)
    assert difficulty_mix(pool, second) == C.GAME_DIFFICULTY_MIX


def test_falls_back_to_other_difficulties():
    pool = make_pool(easy=15, medium=3, hard=2)

    ids = select_questions(pool, [], random.Random(1))

    assert len(set(ids)) == C.QUESTIONS_PER_GAME
    assert difficulty_mix(pool, ids) == {1: 15, 2: 3, 3: 2}


def test_falls_back_to_excluded_questions_when_needed():
    pool = make_pool(easy=7, medium=8, hard=5)
    previous = [qid for qid, _ in pool]

    ids = select_questions(pool, previous, random.Random(1))

    assert sorted(ids) == sorted(previous)


def test_prefers_fresh_questions_within_a_difficulty():
    pool = make_pool()
    excluded = [qid for qid, level in pool if level == 3][:5]  # 5 of the 10 hard ones

    ids = select_questions(pool, excluded, random.Random(3))

    assert set(ids).isdisjoint(excluded)


def test_too_small_pool_returns_none():
    assert select_questions(make_pool(easy=19, medium=0, hard=0), [], random.Random(1)) is None


def test_order_is_shuffled():
    pool = make_pool()
    orders = {
        tuple(dict(pool)[i] for i in select_questions(pool, [], random.Random(s))) for s in range(5)
    }

    assert len(orders) > 1
    assert (1,) * 7 + (2,) * 8 + (3,) * 5 not in orders


def test_choice_order_is_stable_and_a_permutation():
    order = choice_order("secret", "game-1", 0, [40, 10, 30, 20])

    assert sorted(order) == [10, 20, 30, 40]
    assert order == choice_order("secret", "game-1", 0, [10, 20, 30, 40])


def test_choice_order_depends_on_secret_game_and_position():
    ids = [1, 2, 3, 4]
    orders = {
        tuple(choice_order(secret, game, position, ids))
        for secret in ("a", "b", "c")
        for game in ("g1", "g2", "g3")
        for position in range(4)
    }

    assert len(orders) > 6


def test_correct_choice_is_spread_over_slots():
    # Seed files put the correct choice first (lowest id): its slot must vary.
    slots = Counter(
        choice_order("secret", f"game-{n}", 0, [101, 102, 103, 104]).index(101) for n in range(400)
    )

    assert set(slots) == {0, 1, 2, 3}
    assert min(slots.values()) > 60
