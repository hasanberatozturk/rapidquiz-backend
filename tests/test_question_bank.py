"""The question bank files themselves: shape, rules from docs §2, and correct answers."""

import contextlib
import io
from collections import Counter

import pytest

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


def test_every_bank_file_belongs_to_a_category():
    assert set(BANK_SLUGS) <= {category.slug for category in CATEGORIES}
    assert "python" in BANK_SLUGS


@pytest.mark.parametrize("slug", BANK_SLUGS)
def test_bank_is_valid(slug):
    report = validate_questions(load_questions(questions_file(slug)), slug)

    assert report.errors == []
    assert report.warnings == []


@pytest.mark.parametrize("slug", BANK_SLUGS)
def test_bank_difficulty_mix(slug):
    counts = Counter(q.difficulty for q in load_questions(questions_file(slug)))

    assert dict(counts) == C.POOL_DIFFICULTY_MIX


def _run(code: str) -> str:
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            exec(code, {})  # noqa: S102 - our own reviewed question bank
    except Exception:
        return "Hata verir"
    return out.getvalue().rstrip("\n")


PYTHON_CODE_QUESTIONS = [
    pytest.param(q, id=f"python-{n}")
    for n, q in enumerate(load_questions(questions_file("python")), start=1)
    if q.code
]


@pytest.mark.parametrize("question", PYTHON_CODE_QUESTIONS)
def test_python_code_answer_is_the_real_output(question: QuestionData):
    output = _run(question.code)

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
