"""Game flow service: start, serve, answer, result, submit (docs §3, §4, §7, §8)."""

from collections import Counter
from datetime import UTC, datetime, timedelta

import pytest
from django.conf import settings

from apps.quiz import constants as C
from apps.quiz.exceptions import (
    AlreadyAnswered,
    AlreadySubmitted,
    CategoryNotFound,
    CategoryUnavailable,
    GameExpired,
    GameFinished,
    GameNotFinished,
    GameNotFound,
    InvalidChoice,
    InvalidNickname,
    QuestionNotServed,
    ScoreRejected,
    WrongPosition,
)
from apps.quiz.models import Game, GameQuestion, GameStatus, Score
from apps.quiz.services import game_flow
from apps.quiz.services.selection import choice_order
from tests.factories import make_category, make_question

pytestmark = pytest.mark.django_db

T0 = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)


def ms(n: int) -> timedelta:
    return timedelta(milliseconds=n)


@pytest.fixture
def category():
    category = make_category(slug="python", name="Python")
    for difficulty, count in C.POOL_DIFFICULTY_MIX.items():
        for _ in range(count):
            # correct_index=0: the correct choice has the lowest database id.
            make_question(category, difficulty=difficulty, correct_index=0)
    return category


@pytest.fixture
def game(category):
    return game_flow.start_game(category_slug="python", now=T0)


def correct_slot(game: Game, position: int) -> int:
    gq = GameQuestion.objects.get(game=game, position=position)
    choices = list(gq.question.choices.all())
    order = choice_order(settings.SECRET_KEY, str(game.id), position, [c.id for c in choices])
    correct_id = next(c.id for c in choices if c.is_correct)
    return order.index(correct_id) + 1


def wrong_slot(game: Game, position: int) -> int:
    return 1 if correct_slot(game, position) != 1 else 2


def play(game, token, *, start=T0, elapsed=1000, correct=True, count=C.QUESTIONS_PER_GAME):
    """Answer ``count`` questions, each ``elapsed`` ms after it was served."""
    now = start
    result = None
    for position in range(count):
        game_flow.get_current(game.id, token, now=now)
        now += ms(elapsed)
        slot = correct_slot(game, position) if correct else wrong_slot(game, position)
        result = game_flow.submit_answer(game.id, token, position=position, choice_id=slot, now=now)
        now += ms(800)
    return result, now


# --- start ----------------------------------------------------------------------


def test_start_game_fixes_twenty_questions(game):
    game_obj, token = game

    game_obj.refresh_from_db()
    assert game_obj.status == GameStatus.STARTED
    assert game_obj.started_at == T0
    assert game_obj.client_type == "web"
    positions = list(game_obj.game_questions.values_list("position", flat=True))
    assert positions == list(range(C.QUESTIONS_PER_GAME))
    assert game_obj.play_token_hash == game_flow.hash_token(token)
    assert token not in game_obj.play_token_hash


def test_start_game_excludes_previous_questions(category):
    first, _ = game_flow.start_game(category_slug="python", now=T0)
    previous = list(first.game_questions.values_list("question_id", flat=True))

    second, _ = game_flow.start_game(category_slug="python", exclude_question_ids=previous, now=T0)

    assert set(second.game_questions.values_list("question_id", flat=True)).isdisjoint(previous)


def test_start_game_unknown_or_inactive_category(category):
    with pytest.raises(CategoryNotFound):
        game_flow.start_game(category_slug="cobol")

    category.is_active = False
    category.save()
    with pytest.raises(CategoryNotFound):
        game_flow.start_game(category_slug="python")


def test_start_game_needs_twenty_active_questions(category):
    category.questions.filter(id__in=category.questions.values("id")[:21]).update(is_active=False)

    with pytest.raises(CategoryUnavailable):
        game_flow.start_game(category_slug="python")


def test_start_game_client_type(category):
    game_obj, _ = game_flow.start_game(category_slug="python", client_type="android")

    assert game_obj.client_type == "android"


# --- auth -------------------------------------------------------------------------


@pytest.mark.parametrize("bad", ["wrong-token", "", None])
def test_wrong_token_is_not_found(game, bad):
    game_obj, _ = game

    with pytest.raises(GameNotFound):
        game_flow.get_current(game_obj.id, bad, now=T0)


@pytest.mark.parametrize("game_id", ["not-a-uuid", "6f1c1d8e-0000-4000-8000-000000000000"])
def test_unknown_game_is_not_found(game, game_id):
    _, token = game

    with pytest.raises(GameNotFound):
        game_flow.get_current(game_id, token, now=T0)
    with pytest.raises(GameNotFound):
        game_flow.get_result(game_id, token, now=T0)


# --- serve ------------------------------------------------------------------------


def test_first_current_starts_the_timer(game):
    game_obj, token = game

    state = game_flow.get_current(game_obj.id, token, now=T0 + ms(300))

    assert not state.finished
    q = state.question
    assert q.position == 0
    assert q.total_questions == 20
    assert q.remaining_ms == 5000
    assert q.time_limit_ms == 5000
    assert [c.id for c in q.choices] == [1, 2, 3, 4]
    game_obj.refresh_from_db()
    assert game_obj.status == GameStatus.IN_PROGRESS
    assert GameQuestion.objects.get(game=game_obj, position=0).served_at == T0 + ms(300)


def test_current_again_keeps_question_order_and_remaining_time(game):
    game_obj, token = game
    first = game_flow.get_current(game_obj.id, token, now=T0).question

    again = game_flow.get_current(game_obj.id, token, now=T0 + ms(2000)).question

    assert again.text == first.text
    assert again.choices == first.choices
    assert again.remaining_ms == 3000


def test_remaining_time_is_zero_inside_tolerance(game):
    game_obj, token = game
    game_flow.get_current(game_obj.id, token, now=T0)

    state = game_flow.get_current(game_obj.id, token, now=T0 + ms(5300))

    assert state.question.position == 0
    assert state.question.remaining_ms == 0


def test_served_question_does_not_leak_the_answer(game):
    game_obj, token = game

    question = game_flow.get_current(game_obj.id, token, now=T0).question

    for choice in question.choices:
        assert set(vars(choice)) == {"id", "text"}


def test_correct_slot_varies_between_games(category):
    slots = Counter()
    for _ in range(16):
        game_obj, token = game_flow.start_game(category_slug="python", now=T0)
        game_flow.get_current(game_obj.id, token, now=T0)
        slots[correct_slot(game_obj, 0)] += 1

    assert len(slots) > 1


def test_timed_out_question_is_closed_and_next_served(game):
    game_obj, token = game
    game_flow.get_current(game_obj.id, token, now=T0)

    state = game_flow.get_current(game_obj.id, token, now=T0 + ms(5501))

    assert state.question.position == 1
    assert state.question.remaining_ms == 5000
    closed = GameQuestion.objects.get(game=game_obj, position=0)
    assert closed.choice is None
    assert closed.is_correct is False
    assert closed.points == 0
    assert closed.elapsed_ms == 5000


def test_long_absence_closes_only_the_open_question(game):
    game_obj, token = game
    game_flow.get_current(game_obj.id, token, now=T0)

    state = game_flow.get_current(game_obj.id, token, now=T0 + timedelta(minutes=5))

    assert state.question.position == 1


# --- answer -----------------------------------------------------------------------


def test_correct_answer_scores_with_speed_bonus(game):
    game_obj, token = game
    game_flow.get_current(game_obj.id, token, now=T0)

    result = game_flow.submit_answer(
        game_obj.id, token, position=0, choice_id=correct_slot(game_obj, 0), now=T0 + ms(1000)
    )

    assert result.is_correct is True
    assert result.timed_out is False
    assert result.points == 140
    assert result.total_score == 140
    assert result.finished is False
    assert result.correct_choice_id == correct_slot(game_obj, 0)
    game_obj.refresh_from_db()
    assert game_obj.current_index == 1
    gq = GameQuestion.objects.get(game=game_obj, position=0)
    assert gq.choice.is_correct
    assert gq.elapsed_ms == 1000


def test_wrong_answer_scores_zero_and_reveals_correct_slot(game):
    game_obj, token = game
    game_flow.get_current(game_obj.id, token, now=T0)

    result = game_flow.submit_answer(
        game_obj.id, token, position=0, choice_id=wrong_slot(game_obj, 0), now=T0 + ms(800)
    )

    assert result.is_correct is False
    assert result.points == 0
    assert result.correct_choice_id == correct_slot(game_obj, 0)


def test_empty_answer(game):
    game_obj, token = game
    game_flow.get_current(game_obj.id, token, now=T0)

    result = game_flow.submit_answer(
        game_obj.id, token, position=0, choice_id=None, now=T0 + ms(5000)
    )

    assert result.is_correct is False
    assert result.timed_out is False
    assert GameQuestion.objects.get(game=game_obj, position=0).choice is None


def test_answer_inside_tolerance_gets_base_points(game):
    game_obj, token = game
    game_flow.get_current(game_obj.id, token, now=T0)

    result = game_flow.submit_answer(
        game_obj.id, token, position=0, choice_id=correct_slot(game_obj, 0), now=T0 + ms(5400)
    )

    assert result.points == 100


def test_answer_after_tolerance_counts_as_empty(game):
    game_obj, token = game
    game_flow.get_current(game_obj.id, token, now=T0)

    result = game_flow.submit_answer(
        game_obj.id, token, position=0, choice_id=correct_slot(game_obj, 0), now=T0 + ms(5600)
    )

    assert result.timed_out is True
    assert result.is_correct is False
    assert result.points == 0
    assert GameQuestion.objects.get(game=game_obj, position=0).choice is None


def test_second_answer_to_same_question_is_rejected(game):
    game_obj, token = game
    game_flow.get_current(game_obj.id, token, now=T0)
    game_flow.submit_answer(game_obj.id, token, position=0, choice_id=1, now=T0 + ms(500))

    with pytest.raises(AlreadyAnswered):
        game_flow.submit_answer(game_obj.id, token, position=0, choice_id=2, now=T0 + ms(600))


def test_skipping_ahead_is_rejected(game):
    game_obj, token = game
    game_flow.get_current(game_obj.id, token, now=T0)

    with pytest.raises(WrongPosition):
        game_flow.submit_answer(game_obj.id, token, position=1, choice_id=1, now=T0 + ms(500))


def test_answer_before_serving_is_rejected(game):
    game_obj, token = game

    with pytest.raises(QuestionNotServed):
        game_flow.submit_answer(game_obj.id, token, position=0, choice_id=1, now=T0)


@pytest.mark.parametrize("choice_id", [0, 5, -1])
def test_invalid_choice_is_rejected_and_nothing_recorded(game, choice_id):
    game_obj, token = game
    game_flow.get_current(game_obj.id, token, now=T0)

    with pytest.raises(InvalidChoice):
        game_flow.submit_answer(
            game_obj.id, token, position=0, choice_id=choice_id, now=T0 + ms(500)
        )
    game_obj.refresh_from_db()
    assert game_obj.current_index == 0


# --- finishing, result ---------------------------------------------------------------


def test_full_game_finishes(game):
    game_obj, token = game

    last, end = play(game_obj, token, elapsed=1000)

    assert last.finished is True
    assert last.total_score == 20 * 140
    game_obj.refresh_from_db()
    assert game_obj.status == GameStatus.FINISHED
    assert game_obj.finished_at is not None
    assert game_obj.is_suspicious is False
    assert game_flow.get_current(game_obj.id, token, now=end).finished is True
    with pytest.raises(GameFinished):
        game_flow.submit_answer(game_obj.id, token, position=20, choice_id=1, now=end)


def test_result_summary(game):
    game_obj, token = game
    _, now = play(game_obj, token, elapsed=2000, count=10)
    for position in range(10, 20):
        game_flow.get_current(game_obj.id, token, now=now)
        now += ms(3000)
        game_flow.submit_answer(
            game_obj.id, token, position=position, choice_id=wrong_slot(game_obj, position), now=now
        )

    result = game_flow.get_result(game_obj.id, token, now=now)

    assert result.total_score == 10 * 130
    assert result.correct_count == 10
    assert result.total_questions == 20
    assert result.total_time_ms == 10 * 2000 + 10 * 3000
    assert result.avg_time_ms == 2500
    assert result.can_submit is True
    assert result.rank is None


def test_result_before_finish(game):
    game_obj, token = game

    with pytest.raises(GameNotFinished):
        game_flow.get_result(game_obj.id, token, now=T0)


# --- expiry -------------------------------------------------------------------------


def test_stale_game_expires(game):
    game_obj, token = game
    later = T0 + C.GAME_TTL + timedelta(seconds=1)

    with pytest.raises(GameExpired):
        game_flow.get_current(game_obj.id, token, now=later)

    game_obj.refresh_from_db()
    assert game_obj.status == GameStatus.EXPIRED
    with pytest.raises(GameExpired):
        game_flow.get_result(game_obj.id, token, now=later)


def test_stale_unexpired_game_result_is_expired(game):
    game_obj, token = game

    with pytest.raises(GameExpired):
        game_flow.get_result(game_obj.id, token, now=T0 + C.GAME_TTL + timedelta(seconds=1))


# --- submit -------------------------------------------------------------------------


def test_submit_score(game):
    game_obj, token = game
    _, end = play(game_obj, token)

    result = game_flow.submit_score(game_obj.id, token, nickname="  Ayşe ", now=end)

    assert result.rank == 1
    assert result.score == 2800
    assert result.nickname == "Ayşe"
    score = Score.objects.get(game=game_obj)
    assert score.correct_count == 20
    assert score.total_time_ms == 20_000
    game_obj.refresh_from_db()
    assert game_obj.status == GameStatus.SUBMITTED
    summary = game_flow.get_result(game_obj.id, token, now=end)
    assert summary.nickname == "Ayşe"
    assert summary.rank == 1
    assert summary.can_submit is False


def test_submit_twice_is_rejected(game):
    game_obj, token = game
    _, end = play(game_obj, token)
    game_flow.submit_score(game_obj.id, token, nickname="Ali", now=end)

    with pytest.raises(AlreadySubmitted):
        game_flow.submit_score(game_obj.id, token, nickname="Ali", now=end)
    assert Score.objects.count() == 1


def test_submit_unfinished_game_is_rejected(game):
    game_obj, token = game
    play(game_obj, token, count=19)

    with pytest.raises(GameNotFinished):
        game_flow.submit_score(game_obj.id, token, nickname="Ali", now=T0 + ms(60_000))


def test_submit_after_ttl_is_rejected(game):
    game_obj, token = game
    play(game_obj, token)

    with pytest.raises(GameExpired):
        game_flow.submit_score(
            game_obj.id, token, nickname="Ali", now=T0 + C.GAME_TTL + timedelta(seconds=1)
        )
    game_obj.refresh_from_db()
    assert game_obj.status == GameStatus.FINISHED


def test_invalid_nickname_keeps_game_submittable(game):
    game_obj, token = game
    _, end = play(game_obj, token)

    with pytest.raises(InvalidNickname):
        game_flow.submit_score(game_obj.id, token, nickname="<b>", now=end)

    assert game_flow.submit_score(game_obj.id, token, nickname="Ali", now=end).rank == 1


def test_suspicious_game_cannot_be_submitted(game):
    game_obj, token = game
    _, end = play(game_obj, token, elapsed=50)

    game_obj.refresh_from_db()
    assert game_obj.is_suspicious is True
    assert game_flow.get_result(game_obj.id, token, now=end).can_submit is False
    with pytest.raises(ScoreRejected):
        game_flow.submit_score(game_obj.id, token, nickname="Hızlı", now=end)
    assert not Score.objects.exists()


def test_rank_reflects_existing_scores(category):
    ranks = []
    for elapsed in (1000, 3000, 2000):
        game_obj, token = game_flow.start_game(category_slug="python", now=T0)
        _, end = play(game_obj, token, elapsed=elapsed)
        ranks.append(game_flow.submit_score(game_obj.id, token, nickname="x" * 3, now=end).rank)

    assert ranks == [1, 2, 2]
