"""Question bank files: loading and validation.

The bank lives in ``apps/quiz/fixtures/``:

- ``categories.json``: the five categories (slug, name, icon, color).
- ``questions/<slug>.json``: one category's 40 questions.

A question entry looks like::

    {
      "text": "Çıktı nedir?",
      "code": "print(7 // 2)",          # optional, at most 2 lines
      "difficulty": "easy",             # easy | medium | hard
      "choices": ["3", "3.5", "4", "1"],
      "answer": 0                       # index of the correct choice
    }

By convention the correct choice is written first so reviewers find it fast;
choice order is shuffled for every game anyway.
"""

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from . import constants as C
from .models import Difficulty

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
CATEGORIES_FILE = FIXTURES_DIR / "categories.json"
QUESTIONS_DIR = FIXTURES_DIR / "questions"

DIFFICULTY_BY_NAME = {"easy": Difficulty.EASY, "medium": Difficulty.MEDIUM, "hard": Difficulty.HARD}


class QuestionBankError(Exception):
    """A bank file cannot be read at all (missing, not JSON, wrong shape)."""


@dataclass(frozen=True)
class CategoryData:
    slug: str
    name: str
    icon: str
    color: str


@dataclass(frozen=True)
class QuestionData:
    text: str
    code: str
    difficulty: int
    choices: tuple[str, ...]
    answer: int


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise QuestionBankError(f"Dosya bulunamadı: {path}") from exc
    except json.JSONDecodeError as exc:
        raise QuestionBankError(f"{path.name}: geçersiz JSON ({exc})") from exc


def load_categories(path: Path = CATEGORIES_FILE) -> list[CategoryData]:
    raw = _read_json(path)
    if not isinstance(raw, list):
        raise QuestionBankError(f"{path.name}: kök bir liste olmalı.")
    try:
        return [
            CategoryData(
                slug=item["slug"],
                name=item["name"],
                icon=item.get("icon", ""),
                color=item.get("color", ""),
            )
            for item in raw
        ]
    except (KeyError, TypeError) as exc:
        raise QuestionBankError(f"{path.name}: eksik alan ({exc})") from exc


def questions_file(slug: str) -> Path:
    return QUESTIONS_DIR / f"{slug}.json"


def load_questions(path: Path) -> list[QuestionData]:
    """Parse a questions file. Shape errors raise; content rules are in validate_questions."""
    raw = _read_json(path)
    if not isinstance(raw, list):
        raise QuestionBankError(f"{path.name}: kök bir liste olmalı.")
    questions = []
    for number, item in enumerate(raw, start=1):
        try:
            difficulty = DIFFICULTY_BY_NAME[item["difficulty"]]
            questions.append(
                QuestionData(
                    text=item["text"],
                    code=item.get("code") or "",
                    difficulty=difficulty,
                    choices=tuple(item["choices"]),
                    answer=item["answer"],
                )
            )
        except (KeyError, TypeError) as exc:
            raise QuestionBankError(
                f"{path.name}, soru {number}: eksik/geçersiz alan ({exc})"
            ) from exc
    return questions


def validate_question(question: QuestionData, label: str) -> list[str]:
    errors = []
    text = question.text.strip()
    if not text:
        errors.append(f"{label}: soru metni boş.")
    if len(text) > C.QUESTION_TEXT_MAX_LENGTH:
        errors.append(
            f"{label}: soru metni {len(text)} karakter (en fazla {C.QUESTION_TEXT_MAX_LENGTH})."
        )
    if question.code:
        lines = question.code.split("\n")
        if len(lines) > C.CODE_MAX_LINES:
            errors.append(f"{label}: kod {len(lines)} satır (en fazla {C.CODE_MAX_LINES}).")
        for line in lines:
            if len(line) > C.CODE_LINE_MAX_LENGTH:
                errors.append(
                    f"{label}: kod satırı {len(line)} karakter (en fazla {C.CODE_LINE_MAX_LENGTH})."
                )
    if question.difficulty not in Difficulty.values:
        errors.append(f"{label}: geçersiz zorluk {question.difficulty!r}.")
    if len(question.choices) != C.CHOICES_PER_QUESTION:
        errors.append(
            f"{label}: {len(question.choices)} şık var (tam {C.CHOICES_PER_QUESTION} olmalı)."
        )
    if not isinstance(question.answer, int) or not 0 <= question.answer < len(question.choices):
        errors.append(f"{label}: 'answer' geçerli bir şık sırası değil.")
    normalized = [str(choice).strip().casefold() for choice in question.choices]
    if any(not choice for choice in normalized):
        errors.append(f"{label}: boş şık var.")
    if len(set(normalized)) != len(normalized):
        errors.append(f"{label}: aynı şık birden fazla kez yazılmış.")
    for choice in question.choices:
        if len(str(choice)) > C.CHOICE_DISPLAY_MAX_LENGTH:
            errors.append(
                f"{label}: şık {str(choice)!r} {len(str(choice))} karakter "
                f"(en fazla {C.CHOICE_DISPLAY_MAX_LENGTH})."
            )
    return errors


def difficulty_mix_warning(counts: Counter, label: str) -> str | None:
    expected = C.POOL_DIFFICULTY_MIX
    if all(counts.get(level, 0) == n for level, n in expected.items()):
        return None
    got = "/".join(str(counts.get(level, 0)) for level in expected)
    want = "/".join(str(n) for n in expected.values())
    return f"{label}: zorluk dağılımı kolay/orta/zor = {got} (hedef {want})."


def validate_questions(questions: list[QuestionData], label: str) -> Report:
    report = Report()
    for number, question in enumerate(questions, start=1):
        report.errors.extend(validate_question(question, f"{label}, soru {number}"))
    if len(questions) != C.POOL_SIZE_PER_CATEGORY:
        report.errors.append(
            f"{label}: {len(questions)} soru var (tam {C.POOL_SIZE_PER_CATEGORY} olmalı)."
        )
    seen: dict[tuple[str, str], int] = {}
    for number, question in enumerate(questions, start=1):
        key = (question.text.strip().casefold(), question.code.strip())
        if key in seen:
            report.errors.append(f"{label}: soru {number}, soru {seen[key]} ile aynı.")
        seen.setdefault(key, number)
    warning = difficulty_mix_warning(Counter(q.difficulty for q in questions), label)
    if warning:
        report.warnings.append(warning)
    return report
