"""Plain helper functions that create quiz objects for tests."""

import hashlib
import itertools
import secrets

from apps.quiz.models import Category, Choice, Difficulty, Game, GameQuestion, Question, Score

_seq = itertools.count(1)


def make_category(**kwargs) -> Category:
    n = next(_seq)
    defaults = {"slug": f"kategori-{n}", "name": f"Kategori {n}"}
    return Category.objects.create(**{**defaults, **kwargs})


def make_question(
    category: Category | None = None,
    *,
    correct_index: int = 0,
    difficulty: int = Difficulty.EASY,
    **kwargs,
) -> Question:
    category = category or make_category()
    n = next(_seq)
    question = Question.objects.create(
        category=category, text=f"Soru {n}?", difficulty=difficulty, **kwargs
    )
    Choice.objects.bulk_create(
        Choice(question=question, text=f"Şık {i + 1}", is_correct=(i == correct_index))
        for i in range(4)
    )
    return question


def make_game(category: Category | None = None, **kwargs) -> Game:
    category = category or make_category()
    kwargs.setdefault("play_token_hash", hashlib.sha256(secrets.token_bytes(32)).hexdigest())
    return Game.objects.create(category=category, **kwargs)


def make_game_question(game: Game, position: int, question: Question, **kwargs) -> GameQuestion:
    return GameQuestion.objects.create(game=game, position=position, question=question, **kwargs)


def make_score(game: Game | None = None, **kwargs) -> Score:
    game = game or make_game()
    defaults = {
        "category": game.category,
        "nickname": "oyuncu",
        "points": 1000,
        "correct_count": 10,
        "total_time_ms": 40_000,
    }
    return Score.objects.create(game=game, **{**defaults, **kwargs})
