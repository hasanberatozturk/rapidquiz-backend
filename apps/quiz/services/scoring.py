"""Scoring rules (docs §4) as pure functions.

    points = 100 + round(50 * (5000 - t) / 5000)   if correct
           = 0                                     if wrong or timed out

t is the server-measured time in ms, clamped to 0..5000. An answer arriving
within the 500 ms latency tolerance (5000 < t <= 5500) still counts and earns
the base points with no bonus (decision 2026-12-15). ``round`` is half-up, not
Python's banker's rounding.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from apps.quiz import constants as C


def clamp_elapsed_ms(elapsed_ms: int) -> int:
    return max(0, min(elapsed_ms, C.TIME_LIMIT_MS))


def is_in_time(elapsed_ms: int) -> bool:
    """True while an answer is still accepted (time limit + latency tolerance)."""
    return elapsed_ms <= C.TIME_LIMIT_MS + C.LATENCY_TOLERANCE_MS


def speed_bonus(elapsed_ms: int) -> int:
    t = clamp_elapsed_ms(elapsed_ms)
    numerator = C.MAX_SPEED_BONUS * (C.TIME_LIMIT_MS - t)
    # Half-up rounding in integer arithmetic.
    return (2 * numerator + C.TIME_LIMIT_MS) // (2 * C.TIME_LIMIT_MS)


def question_points(*, is_correct: bool, elapsed_ms: int) -> int:
    if not is_correct or not is_in_time(elapsed_ms):
        return 0
    return C.BASE_POINTS + speed_bonus(elapsed_ms)


@dataclass(frozen=True)
class AnswerRecord:
    is_correct: bool
    elapsed_ms: int


def is_suspicious(answers: Iterable[AnswerRecord]) -> bool:
    """At least 80 % of the correct answers came in under 100 ms (decision 2026-12-15)."""
    correct_times = [a.elapsed_ms for a in answers if a.is_correct]
    if not correct_times:
        return False
    too_fast = sum(1 for t in correct_times if t < C.SUSPICIOUS_ANSWER_MS)
    return too_fast >= C.SUSPICIOUS_CORRECT_RATIO * len(correct_times)


@dataclass(frozen=True)
class GameSummary:
    correct_count: int
    total_time_ms: int
    avg_time_ms: int


def summarize(answers: Iterable[AnswerRecord]) -> GameSummary:
    answers = list(answers)
    total = sum(clamp_elapsed_ms(a.elapsed_ms) for a in answers)
    return GameSummary(
        correct_count=sum(1 for a in answers if a.is_correct),
        total_time_ms=total,
        avg_time_ms=round(total / len(answers)) if answers else 0,
    )
