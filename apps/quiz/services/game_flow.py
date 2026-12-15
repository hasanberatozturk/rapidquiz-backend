"""Game flow (docs §3, §4, §7): start, serve, answer, result, submit.

Every operation takes ``now`` so tests can control the clock. Operations on a
running game lock its row (SELECT ... FOR UPDATE), so a double click or two tabs
cannot answer the same question twice.

Choice ids sent to clients are display slots 1-4 of a per-game order keyed with
the server secret, never database ids: seed files list the correct choice first,
so database ids would reveal the answer.
"""

import hashlib
import hmac
import random
import secrets
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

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
    QuestionNotServed,
    ScoreRejected,
    WrongPosition,
)
from apps.quiz.models import (
    Category,
    Choice,
    ClientType,
    Game,
    GameQuestion,
    GameStatus,
    Question,
    Score,
)

from . import leaderboard, scoring
from .nickname import clean_nickname
from .selection import choice_order, select_questions

OPEN_STATUSES = (GameStatus.STARTED, GameStatus.IN_PROGRESS)
DONE_STATUSES = (GameStatus.FINISHED, GameStatus.SUBMITTED)


# --- Results handed to the API layer ------------------------------------------


@dataclass(frozen=True)
class ServedChoice:
    id: int  # display slot 1..4
    text: str


@dataclass(frozen=True)
class ServedQuestion:
    position: int
    total_questions: int
    text: str
    code_snippet: str
    choices: list[ServedChoice]
    remaining_ms: int
    time_limit_ms: int


@dataclass(frozen=True)
class CurrentState:
    finished: bool
    question: ServedQuestion | None


@dataclass(frozen=True)
class AnswerResult:
    position: int
    is_correct: bool
    timed_out: bool
    correct_choice_id: int
    points: int
    total_score: int
    finished: bool


@dataclass(frozen=True)
class GameResult:
    category_slug: str
    status: str
    total_score: int
    correct_count: int
    total_questions: int
    total_time_ms: int
    avg_time_ms: int
    can_submit: bool
    nickname: str | None
    rank: int | None


@dataclass(frozen=True)
class SubmitResult:
    rank: int
    score: int
    nickname: str


# --- Tokens -----------------------------------------------------------------------


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_play_token() -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


# --- Helpers ----------------------------------------------------------------------


def _elapsed_ms(since: datetime, now: datetime) -> int:
    return max(0, int((now - since).total_seconds() * 1000))


def _is_stale(game: Game, now: datetime) -> bool:
    return now - game.started_at > C.GAME_TTL


def _check_not_expired(game: Game, now: datetime) -> None:
    if game.status == GameStatus.EXPIRED:
        raise GameExpired()
    if game.status != GameStatus.SUBMITTED and _is_stale(game, now):
        raise GameExpired()


def _locked_game(game_id, token: str) -> Game:
    try:
        game = (
            Game.objects.select_for_update(of=("self",)).select_related("category").get(pk=game_id)
        )
    except Game.DoesNotExist, ValidationError, ValueError:
        raise GameNotFound() from None
    if not hmac.compare_digest(game.play_token_hash, hash_token(token or "")):
        raise GameNotFound()
    return game


def _game_operation[T](game_id, token: str, now: datetime, fn: Callable[[Game], T]) -> T:
    """Run ``fn`` on the locked, valid game; persist expiry when the game went stale."""
    try:
        with transaction.atomic():
            game = _locked_game(game_id, token)
            _check_not_expired(game, now)
            return fn(game)
    except GameExpired:
        # The transaction rolled back; mark an unfinished game expired outside it.
        Game.objects.filter(pk=game_id, status__in=OPEN_STATUSES).update(status=GameStatus.EXPIRED)
        raise


def _current_game_question(game: Game) -> GameQuestion:
    return (
        game.game_questions.select_related("question")
        .prefetch_related("question__choices")
        .get(position=game.current_index)
    )


def _display_order(game: Game, gq: GameQuestion) -> list[Choice]:
    choices = {choice.id: choice for choice in gq.question.choices.all()}
    order = choice_order(settings.SECRET_KEY, str(game.id), gq.position, list(choices))
    return [choices[choice_id] for choice_id in order]


def _serve(game: Game, gq: GameQuestion, now: datetime) -> ServedQuestion:
    elapsed = _elapsed_ms(gq.served_at, now)
    return ServedQuestion(
        position=gq.position,
        total_questions=C.QUESTIONS_PER_GAME,
        text=gq.question.text,
        code_snippet=gq.question.code_snippet,
        choices=[
            ServedChoice(id=slot, text=choice.text)
            for slot, choice in enumerate(_display_order(game, gq), start=1)
        ],
        remaining_ms=max(0, C.TIME_LIMIT_MS - elapsed),
        time_limit_ms=C.TIME_LIMIT_MS,
    )


def _answer_records(game: Game) -> list[scoring.AnswerRecord]:
    return [
        scoring.AnswerRecord(is_correct=bool(is_correct), elapsed_ms=elapsed or 0)
        for is_correct, elapsed in game.game_questions.filter(answered_at__isnull=False)
        .order_by("position")
        .values_list("is_correct", "elapsed_ms")
    ]


def _record_answer(
    game: Game,
    gq: GameQuestion,
    *,
    choice: Choice | None,
    is_correct: bool,
    elapsed_ms: int,
    points: int,
    now: datetime,
) -> None:
    gq.answered_at = now
    gq.choice = choice
    gq.is_correct = is_correct
    gq.elapsed_ms = scoring.clamp_elapsed_ms(elapsed_ms)
    gq.points = points
    gq.save(update_fields=["answered_at", "choice", "is_correct", "elapsed_ms", "points"])

    game.total_score += points
    game.current_index += 1
    fields = ["total_score", "current_index"]
    if game.status == GameStatus.STARTED:
        game.status = GameStatus.IN_PROGRESS
        fields.append("status")
    if game.current_index >= C.QUESTIONS_PER_GAME:
        game.status = GameStatus.FINISHED
        game.finished_at = now
        game.is_suspicious = scoring.is_suspicious(_answer_records(game))
        fields += ["status", "finished_at", "is_suspicious"]
    game.save(update_fields=list(dict.fromkeys(fields)))


# --- Operations -------------------------------------------------------------------


def start_game(
    *,
    category_slug: str,
    client_type: str = ClientType.WEB,
    exclude_question_ids: Iterable[int] = (),
    now: datetime | None = None,
    rng: random.Random | None = None,
) -> tuple[Game, str]:
    """Create a game with 20 fixed questions. Returns the game and its play token."""
    now = now or timezone.now()
    rng = rng or random.SystemRandom()
    try:
        category = Category.objects.get(slug=category_slug, is_active=True)
    except Category.DoesNotExist:
        raise CategoryNotFound() from None

    pool = Question.objects.filter(category=category, is_active=True).values_list(
        "id", "difficulty"
    )
    question_ids = select_questions(pool, exclude_question_ids, rng)
    if question_ids is None:
        raise CategoryUnavailable()

    token, token_hash = new_play_token()
    with transaction.atomic():
        game = Game.objects.create(
            category=category,
            play_token_hash=token_hash,
            client_type=client_type,
        )
        # started_at is auto_now_add; align it with the injected clock.
        Game.objects.filter(pk=game.pk).update(started_at=now)
        game.started_at = now
        GameQuestion.objects.bulk_create(
            GameQuestion(game=game, position=position, question_id=question_id)
            for position, question_id in enumerate(question_ids)
        )
    return game, token


def get_current(game_id, token: str, *, now: datetime | None = None) -> CurrentState:
    """The question at current_index. Its timer starts on the first call.

    Calling again returns the same question with the remaining time. A question
    whose time (plus tolerance) ran out is closed as unanswered and the next one
    is served.
    """
    now = now or timezone.now()

    def op(game: Game) -> CurrentState:
        while game.status not in DONE_STATUSES:
            gq = _current_game_question(game)
            if gq.served_at is None:
                gq.served_at = now
                gq.save(update_fields=["served_at"])
                if game.status == GameStatus.STARTED:
                    game.status = GameStatus.IN_PROGRESS
                    game.save(update_fields=["status"])
                return CurrentState(finished=False, question=_serve(game, gq, now))
            if scoring.is_in_time(_elapsed_ms(gq.served_at, now)):
                return CurrentState(finished=False, question=_serve(game, gq, now))
            _record_answer(
                game,
                gq,
                choice=None,
                is_correct=False,
                elapsed_ms=C.TIME_LIMIT_MS,
                points=0,
                now=now,
            )
        return CurrentState(finished=True, question=None)

    return _game_operation(game_id, token, now, op)


def submit_answer(
    game_id,
    token: str,
    *,
    position: int,
    choice_id: int | None,
    now: datetime | None = None,
) -> AnswerResult:
    """Answer the current question; ``choice_id`` is a display slot, None means no answer."""
    now = now or timezone.now()

    def op(game: Game) -> AnswerResult:
        if game.status in DONE_STATUSES:
            raise GameFinished()
        if position < game.current_index:
            raise AlreadyAnswered()
        if position > game.current_index:
            raise WrongPosition()
        gq = _current_game_question(game)
        if gq.served_at is None:
            raise QuestionNotServed()

        order = _display_order(game, gq)
        if choice_id is not None and not 1 <= choice_id <= len(order):
            raise InvalidChoice()

        elapsed = _elapsed_ms(gq.served_at, now)
        timed_out = not scoring.is_in_time(elapsed)
        chosen = None if choice_id is None or timed_out else order[choice_id - 1]
        is_correct = bool(chosen and chosen.is_correct)
        points = scoring.question_points(is_correct=is_correct, elapsed_ms=elapsed)
        _record_answer(
            game,
            gq,
            choice=chosen,
            is_correct=is_correct,
            elapsed_ms=elapsed,
            points=points,
            now=now,
        )
        correct_slot = next(slot for slot, c in enumerate(order, start=1) if c.is_correct)
        return AnswerResult(
            position=position,
            is_correct=is_correct,
            timed_out=timed_out,
            correct_choice_id=correct_slot,
            points=points,
            total_score=game.total_score,
            finished=game.status == GameStatus.FINISHED,
        )

    return _game_operation(game_id, token, now, op)


def get_result(game_id, token: str, *, now: datetime | None = None) -> GameResult:
    """Summary of a finished game (also after its score was submitted)."""
    now = now or timezone.now()
    try:
        game = Game.objects.select_related("category").get(pk=game_id)
    except Game.DoesNotExist, ValidationError, ValueError:
        raise GameNotFound() from None
    if not hmac.compare_digest(game.play_token_hash, hash_token(token or "")):
        raise GameNotFound()
    if game.status == GameStatus.EXPIRED:
        raise GameExpired()
    if game.status in OPEN_STATUSES:
        if _is_stale(game, now):
            raise GameExpired()
        raise GameNotFinished()

    summary = scoring.summarize(_answer_records(game))
    score = Score.objects.filter(game=game).first()
    return GameResult(
        category_slug=game.category.slug,
        status=game.status,
        total_score=game.total_score,
        correct_count=summary.correct_count,
        total_questions=C.QUESTIONS_PER_GAME,
        total_time_ms=summary.total_time_ms,
        avg_time_ms=summary.avg_time_ms,
        can_submit=(
            game.status == GameStatus.FINISHED
            and not game.is_suspicious
            and not _is_stale(game, now)
        ),
        nickname=score.nickname if score else None,
        rank=leaderboard.rank_of(score) if score else None,
    )


def submit_score(
    game_id, token: str, *, nickname: str, now: datetime | None = None
) -> SubmitResult:
    """Write a finished game to the leaderboard under ``nickname``."""
    now = now or timezone.now()

    def op(game: Game) -> SubmitResult:
        if game.status == GameStatus.SUBMITTED:
            raise AlreadySubmitted()
        if game.status != GameStatus.FINISHED:
            raise GameNotFinished()
        if game.is_suspicious:
            raise ScoreRejected()
        clean = clean_nickname(nickname)
        summary = scoring.summarize(_answer_records(game))
        try:
            with transaction.atomic():
                score = Score.objects.create(
                    game=game,
                    category=game.category,
                    nickname=clean,
                    points=game.total_score,
                    correct_count=summary.correct_count,
                    total_time_ms=summary.total_time_ms,
                )
        except IntegrityError:
            raise AlreadySubmitted() from None
        game.status = GameStatus.SUBMITTED
        game.save(update_fields=["status"])
        leaderboard.invalidate(game.category.slug)
        return SubmitResult(rank=leaderboard.rank_of(score), score=score.points, nickname=clean)

    return _game_operation(game_id, token, now, op)
