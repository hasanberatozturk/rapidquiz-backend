"""Database-level guarantees from docs §6."""

from datetime import timedelta

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.quiz import constants as C
from apps.quiz.models import BlockedWord, Choice, GameQuestion, Score
from tests.factories import (
    make_category,
    make_game,
    make_game_question,
    make_question,
    make_score,
)

pytestmark = pytest.mark.django_db


def assert_integrity_error(fn):
    with pytest.raises(IntegrityError), transaction.atomic():
        fn()


def test_constants_match_spec():
    assert C.MAX_POINTS_PER_QUESTION == 150
    assert C.MAX_GAME_SCORE == 3000


# --- Choice -------------------------------------------------------------------


def test_only_one_correct_choice_per_question():
    question = make_question()

    assert_integrity_error(
        lambda: Choice.objects.create(question=question, text="İkinci doğru", is_correct=True)
    )


def test_many_wrong_choices_are_allowed():
    question = make_question()
    Choice.objects.create(question=question, text="Yanlış", is_correct=False)

    assert question.choices.filter(is_correct=False).count() == 4


def test_correct_choice_can_move_to_another_choice():
    question = make_question(correct_index=0)
    first, second = question.choices.all()[:2]

    first.is_correct = False
    first.save()
    second.is_correct = True
    second.save()

    assert question.choices.get(is_correct=True) == second


# --- Question -----------------------------------------------------------------


def test_question_difficulty_must_be_1_to_3():
    category = make_category()

    assert_integrity_error(lambda: make_question(category, difficulty=4))


def test_category_with_questions_cannot_be_deleted():
    from django.db.models import ProtectedError

    question = make_question()

    with pytest.raises(ProtectedError):
        question.category.delete()


# --- Game ---------------------------------------------------------------------


def test_new_game_defaults():
    game = make_game()

    assert game.status == "started"
    assert game.current_index == 0
    assert game.total_score == 0
    assert game.is_suspicious is False
    assert game.client_type == "web"
    assert game.started_at is not None
    assert game.id.version == 4


@pytest.mark.parametrize(
    "field_values",
    [
        {"status": "paused"},
        {"client_type": "desktop"},
        {"current_index": C.QUESTIONS_PER_GAME + 1},
        {"total_score": C.MAX_GAME_SCORE + 1},
    ],
)
def test_game_rejects_invalid_values(field_values):
    assert_integrity_error(lambda: make_game(**field_values))


def test_play_token_hash_is_unique():
    game = make_game()

    assert_integrity_error(
        lambda: make_game(category=game.category, play_token_hash=game.play_token_hash)
    )


# --- GameQuestion ---------------------------------------------------------------


def test_position_is_unique_per_game():
    game = make_game()
    make_game_question(game, 0, make_question(game.category))

    assert_integrity_error(lambda: make_game_question(game, 0, make_question(game.category)))


def test_same_question_cannot_appear_twice_in_a_game():
    game = make_game()
    question = make_question(game.category)
    make_game_question(game, 0, question)

    assert_integrity_error(lambda: make_game_question(game, 1, question))


def test_same_question_can_appear_in_different_games():
    question = make_question()
    make_game_question(make_game(question.category), 0, question)
    make_game_question(make_game(question.category), 0, question)


@pytest.mark.parametrize(
    ("position", "points"),
    [(C.QUESTIONS_PER_GAME, 0), (0, C.MAX_POINTS_PER_QUESTION + 1)],
)
def test_game_question_ranges(position, points):
    game = make_game()

    assert_integrity_error(
        lambda: make_game_question(game, position, make_question(game.category), points=points)
    )


def test_answer_fields_require_answered_at():
    game = make_game()
    question = make_question(game.category)
    choice = question.choices.first()

    assert_integrity_error(
        lambda: make_game_question(game, 0, question, choice=choice, is_correct=True)
    )


def test_timed_out_answer_has_no_choice():
    game = make_game()
    now = timezone.now()

    gq = make_game_question(
        game,
        0,
        make_question(game.category),
        served_at=now - timedelta(seconds=6),
        answered_at=now,
        is_correct=False,
        elapsed_ms=C.TIME_LIMIT_MS,
    )

    assert gq.choice is None


def test_deleting_a_game_removes_its_questions():
    game = make_game()
    make_game_question(game, 0, make_question(game.category))

    game_id = game.id
    game.delete()

    assert not GameQuestion.objects.filter(game_id=game_id).exists()


# --- Score ----------------------------------------------------------------------


def test_a_game_is_scored_at_most_once():
    score = make_score()

    assert_integrity_error(lambda: make_score(game=score.game))


@pytest.mark.parametrize(
    "field_values",
    [{"points": C.MAX_GAME_SCORE + 1}, {"correct_count": C.QUESTIONS_PER_GAME + 1}],
)
def test_score_ranges(field_values):
    assert_integrity_error(lambda: make_score(**field_values))


def test_leaderboard_order_breaks_ties():
    category = make_category()
    late = make_score(make_game(category), nickname="yavas", points=2000, total_time_ms=50_000)
    early = make_score(make_game(category), nickname="eski", points=2000, total_time_ms=30_000)
    newer = make_score(make_game(category), nickname="yeni", points=2000, total_time_ms=30_000)
    top = make_score(make_game(category), nickname="lider", points=2500, total_time_ms=90_000)

    ordered = list(Score.objects.filter(category=category))

    assert ordered == [top, early, newer, late]


def test_leaderboard_query_uses_index():
    from django.db import connection

    category = make_category()
    with connection.cursor() as cursor:
        # The table is tiny in tests; force the planner to show which index it would use.
        cursor.execute("SET enable_seqscan = off")
        cursor.execute("SET enable_bitmapscan = off")
        sql, params = Score.objects.filter(category=category)[
            : C.LEADERBOARD_SIZE
        ].query.sql_with_params()
        cursor.execute(f"EXPLAIN {sql}", params)  # noqa: S608
        plan = "\n".join(row[0] for row in cursor.fetchall())
        cursor.execute("RESET enable_seqscan")
        cursor.execute("RESET enable_bitmapscan")

    assert "score_leaderboard_idx" in plan
    assert "Sort" not in plan


# --- BlockedWord ----------------------------------------------------------------


def test_blocked_word_is_unique_case_insensitive():
    BlockedWord.objects.create(word="Kotu")

    assert_integrity_error(lambda: BlockedWord.objects.create(word="kotu"))
