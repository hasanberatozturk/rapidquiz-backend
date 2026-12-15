"""The question bank files themselves: shape, rules from docs §2, and correct answers."""

import contextlib
import io
import os
import shutil
import subprocess
from collections import Counter

import pytest
from django.db import DatabaseError, connection, transaction

from apps.quiz import constants as C
from apps.quiz.question_bank import (
    QUESTIONS_DIR,
    QuestionData,
    load_categories,
    load_questions,
    questions_file,
    validate_question,
    validate_questions,
)

CATEGORIES = load_categories()
BANK_SLUGS = sorted(path.stem for path in QUESTIONS_DIR.glob("*.json"))


def test_categories_file():
    slugs = [category.slug for category in CATEGORIES]

    assert len(slugs) == 5
    assert len(set(slugs)) == len(slugs)
    assert all(category.name and category.color.startswith("#") for category in CATEGORIES)


def test_every_category_has_a_bank_file():
    assert set(BANK_SLUGS) <= {category.slug for category in CATEGORIES}
    assert set(BANK_SLUGS) == {category.slug for category in CATEGORIES}


@pytest.mark.parametrize("slug", BANK_SLUGS)
def test_bank_is_valid(slug):
    report = validate_questions(load_questions(questions_file(slug)), slug)

    assert report.errors == []
    assert report.warnings == []


@pytest.mark.parametrize("slug", BANK_SLUGS)
def test_bank_difficulty_mix(slug):
    counts = Counter(q.difficulty for q in load_questions(questions_file(slug)))

    assert dict(counts) == C.POOL_DIFFICULTY_MIX


# --- Code questions: the marked answer must be the real output -----------------
# Multi-line output (or a multi-column SQL row) is joined with ", " (e.g. "2, 1");
# an error means "Hata verir".

NODE = shutil.which("node")


def _run_python(code: str) -> str:
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            exec(code, {})  # noqa: S102 - our own reviewed question bank
    except Exception:
        return "Hata verir"
    return ", ".join(out.getvalue().rstrip("\n").split("\n"))


def _run_javascript(code: str) -> str:
    if NODE is None:
        if os.environ.get("CI"):
            pytest.fail("CI'da node bulunmalı")
        pytest.skip("node bulunamadı")
    result = subprocess.run(  # noqa: S603 - fixed binary, our own question bank
        [NODE, "-e", code], capture_output=True, text=True, encoding="utf-8", timeout=10
    )
    if result.returncode != 0:
        return "Hata verir"
    return ", ".join(result.stdout.rstrip("\n").split("\n"))


def _format_sql_value(value) -> str:
    """Render a value the way psql shows it: NULL, true/false, plain numbers."""
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _run_sql(code: str) -> str:
    """Run on the PostgreSQL test database; single-row results only."""
    if connection.vendor != "postgresql":
        pytest.skip("SQL soruları PostgreSQL ile doğrulanır")
    try:
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute(code)
            rows = cursor.fetchall()
    except DatabaseError:
        return "Hata verir"
    if not rows:
        return "Satır dönmez"
    assert len(rows) == 1, "SQL soruları tek satır döndürmeli"
    return ", ".join(_format_sql_value(value) for value in rows[0])


RUNNERS = {
    "python": _run_python,
    "javascript": _run_javascript,
    "veritabani": _run_sql,
    "algoritma": _run_python,
}
NEEDS_DB = {"veritabani"}

CODE_QUESTIONS = [
    pytest.param(
        slug,
        q,
        id=f"{slug}-{n}",
        marks=[pytest.mark.django_db] if slug in NEEDS_DB else [],
    )
    for slug in BANK_SLUGS
    if slug in RUNNERS
    for n, q in enumerate(load_questions(questions_file(slug)), start=1)
    if q.code
]


def test_every_bank_with_code_has_a_runner():
    for slug in BANK_SLUGS:
        if any(q.code for q in load_questions(questions_file(slug))) and slug not in RUNNERS:
            pytest.fail(f"{slug}: kod soruları var ama çalıştırıcı yok")


@pytest.mark.parametrize(("slug", "question"), CODE_QUESTIONS)
def test_code_answer_is_the_real_output(slug: str, question: QuestionData):
    output = RUNNERS[slug](question.code)

    assert output == question.choices[question.answer]
    wrong = [c for i, c in enumerate(question.choices) if i != question.answer]
    assert output not in wrong


# --- Validation rules -----------------------------------------------------------


def _question(**overrides) -> QuestionData:
    values = {
        "text": "Soru?",
        "code": "",
        "difficulty": 1,
        "choices": ("a", "b", "c", "d"),
        "answer": 0,
    }
    return QuestionData(**{**values, **overrides})


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"text": " "}, "boş"),
        ({"text": "x" * (C.QUESTION_TEXT_MAX_LENGTH + 1)}, "soru metni"),
        ({"code": "a\nb\nc"}, "3 satır"),
        ({"code": "x" * (C.CODE_LINE_MAX_LENGTH + 1)}, "kod satırı"),
        ({"difficulty": 4}, "zorluk"),
        ({"choices": ("a", "b", "c")}, "3 şık"),
        ({"answer": 4}, "answer"),
        ({"choices": ("a", "b", "c", "A")}, "aynı şık"),
        ({"choices": ("a", "b", "c", "")}, "boş şık"),
        ({"choices": ("a", "b", "c", "x" * (C.CHOICE_DISPLAY_MAX_LENGTH + 1))}, "karakter"),
    ],
)
def test_validate_question_rejects(overrides, message):
    errors = validate_question(_question(**overrides), "t")

    assert any(message in error for error in errors), errors


def test_validate_question_accepts_good_question():
    assert validate_question(_question(code="print(1)\nprint(2)"), "t") == []


def test_validate_questions_counts_and_duplicates():
    questions = [_question(text=f"Soru {i}?") for i in range(C.POOL_SIZE_PER_CATEGORY - 1)]
    questions.append(_question(text="Soru 0?"))

    report = validate_questions(questions, "t")

    assert any("soru 1 ile aynı" in error for error in report.errors)
    assert any("zorluk dağılımı" in warning for warning in report.warnings)


def test_validate_questions_wrong_count():
    report = validate_questions([_question()], "t")

    assert any("tam 40" in error for error in report.errors)
