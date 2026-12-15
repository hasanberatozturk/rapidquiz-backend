"""Scoring formula boundaries (docs §4, §11 test strategy)."""

import pytest

from apps.quiz.services.scoring import (
    AnswerRecord,
    is_in_time,
    is_suspicious,
    question_points,
    speed_bonus,
    summarize,
)


@pytest.mark.parametrize(
    ("elapsed_ms", "points"),
    [
        (0, 150),
        (-20, 150),  # clock skew never gives more than the maximum
        (1000, 140),
        (2500, 125),
        (4999, 100),
        (5000, 100),
        (5001, 100),  # within the 500 ms tolerance: base points, no bonus
        (5500, 100),
        (5501, 0),  # too late: counts as no answer
        (60_000, 0),
    ],
)
def test_correct_answer_points(elapsed_ms, points):
    assert question_points(is_correct=True, elapsed_ms=elapsed_ms) == points


@pytest.mark.parametrize("elapsed_ms", [0, 2500, 5000, 5500, 9000])
def test_wrong_answer_is_zero(elapsed_ms):
    assert question_points(is_correct=False, elapsed_ms=elapsed_ms) == 0


@pytest.mark.parametrize(
    ("elapsed_ms", "bonus"),
    [
        (50, 50),  # 49.5 rounds up (Python's round() would give 50 too)
        (150, 49),  # 48.5 rounds up; Python's banker's round() would give 48
        (250, 48),  # 47.5 -> 48
        (100, 49),  # 49.0
    ],
)
def test_speed_bonus_rounds_half_up(elapsed_ms, bonus):
    assert speed_bonus(elapsed_ms) == bonus


def test_is_in_time():
    assert is_in_time(5500)
    assert not is_in_time(5501)


def _answers(*pairs):
    return [AnswerRecord(is_correct=c, elapsed_ms=t) for c, t in pairs]


@pytest.mark.parametrize(
    ("answers", "expected"),
    [
        ([], False),
        (_answers((False, 10), (False, 20)), False),  # fast but wrong is not suspicious
        (_answers((True, 50), (True, 60), (True, 70), (True, 80), (True, 900)), True),  # 80 %
        (_answers((True, 50), (True, 60), (True, 70), (True, 800), (True, 900)), False),  # 60 %
        (_answers((True, 99)), True),
        (_answers((True, 100)), False),  # threshold is strictly below 100 ms
    ],
)
def test_is_suspicious(answers, expected):
    assert is_suspicious(answers) is expected


def test_summarize_clamps_times():
    summary = summarize(_answers((True, 1000), (False, 5000), (False, 5400)))

    assert summary.correct_count == 1
    assert summary.total_time_ms == 11_000
    assert summary.avg_time_ms == 3667


def test_summarize_empty():
    assert summarize([]).avg_time_ms == 0
