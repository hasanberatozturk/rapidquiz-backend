"""seed_questions and check_questions management commands."""

from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.quiz import constants as C
from apps.quiz.models import Category, Choice, Question
from apps.quiz.question_bank import QUESTIONS_DIR, load_categories

pytestmark = pytest.mark.django_db

ALL_SLUGS = {c.slug for c in load_categories()}
# Every category has a bank file now. To keep testing the "no bank file yet" path,
# one bank is hidden from seed_questions unless a test is marked all_banks.
NO_BANK_SLUG = "algoritma"
BANK_SLUGS = {path.stem for path in QUESTIONS_DIR.glob("*.json")} - {NO_BANK_SLUG}


@pytest.fixture(autouse=True)
def hide_one_bank(request, monkeypatch):
    if request.node.get_closest_marker("all_banks"):
        return
    from apps.quiz.management.commands import seed_questions

    real = seed_questions.questions_file

    def questions_file(slug):
        return QUESTIONS_DIR / "__hidden__.json" if slug == NO_BANK_SLUG else real(slug)

    monkeypatch.setattr(seed_questions, "questions_file", questions_file)


def run(command: str, *args, **kwargs) -> tuple[str, str]:
    out, err = StringIO(), StringIO()
    call_command(command, *args, stdout=out, stderr=err, **kwargs)
    return out.getvalue(), err.getvalue()


# --- seed_questions -------------------------------------------------------------


def test_seed_loads_python_and_creates_all_categories():
    out, _ = run("seed_questions")

    assert set(Category.objects.values_list("slug", flat=True)) == ALL_SLUGS
    python = Category.objects.get(slug="python")
    assert python.is_active
    assert python.questions.count() == C.POOL_SIZE_PER_CATEGORY
    assert "python: 40 soru yüklendi" in out


def test_seed_stores_choices_and_the_correct_answer():
    run("seed_questions", category=["python"])

    question = Question.objects.get(code_snippet="print(7 // 2)")
    assert question.difficulty == 1
    assert list(question.choices.values_list("text", flat=True)) == ["3", "3.5", "4", "1"]
    assert question.choices.get(is_correct=True).text == "3"
    assert Choice.objects.filter(is_correct=True).count() == C.POOL_SIZE_PER_CATEGORY


def test_categories_without_questions_stay_inactive():
    run("seed_questions")

    inactive = set(Category.objects.filter(is_active=False).values_list("slug", flat=True))
    assert inactive == ALL_SLUGS - BANK_SLUGS


def test_seed_twice_without_flag_is_an_error():
    run("seed_questions")

    with pytest.raises(CommandError, match="zaten soru var"):
        run("seed_questions")
    assert Question.objects.count() == C.POOL_SIZE_PER_CATEGORY * len(BANK_SLUGS)


def test_seed_if_empty_skips_existing_and_keeps_admin_edits():
    run("seed_questions", category=["python"])
    python = Category.objects.get(slug="python")
    python.name = "Python 3"
    python.save()
    Question.objects.filter(category=python).update(is_active=False)

    out, _ = run("seed_questions", category=["python"], if_empty=True)

    python.refresh_from_db()
    assert python.name == "Python 3"
    assert Question.objects.count() == C.POOL_SIZE_PER_CATEGORY
    assert not Question.objects.filter(is_active=True).exists()
    assert "python: zaten soruları var, atlandı." in out


def test_seed_unknown_category():
    with pytest.raises(CommandError, match="Bilinmeyen kategori"):
        run("seed_questions", category=["cobol"])


def test_placeholders_require_debug(settings):
    settings.DEBUG = False

    with pytest.raises(CommandError, match="DEBUG"):
        run("seed_questions", placeholders=True)
    assert not Question.objects.exists()


def test_placeholders_fill_missing_categories(settings):
    settings.DEBUG = True

    run("seed_questions", placeholders=True)

    assert Category.objects.filter(is_active=True).count() == len(ALL_SLUGS)
    for category in Category.objects.all():
        assert category.questions.count() == C.POOL_SIZE_PER_CATEGORY
    no_bank = Category.objects.get(slug=NO_BANK_SLUG)
    assert no_bank.questions.filter(text__startswith="[Yer tutucu]").count() == 40
    js = Category.objects.get(slug="javascript")
    assert not js.questions.filter(text__startswith="[Yer tutucu]").exists()


def _fill_with_placeholders(slug: str) -> Category:
    from apps.quiz.management.commands.seed_questions import placeholder_questions

    category = Category.objects.create(slug=slug, name=slug)
    for item in placeholder_questions(slug):
        question = Question.objects.create(
            category=category, text=item.text, difficulty=item.difficulty
        )
        Choice.objects.bulk_create(
            Choice(question=question, text=t, is_correct=(i == item.answer))
            for i, t in enumerate(item.choices)
        )
    return category


def test_real_bank_replaces_placeholders():
    _fill_with_placeholders("python")

    out, _ = run("seed_questions", category=["python"], if_empty=True)

    assert "python: 40 yer tutucu soru silindi." in out
    assert "python: 40 soru yüklendi (dosya)." in out
    assert not Question.objects.filter(text__startswith="[Yer tutucu]").exists()
    assert Question.objects.filter(category__slug="python").count() == C.POOL_SIZE_PER_CATEGORY


def test_placeholders_used_in_games_are_not_deleted():
    from tests.factories import make_game, make_game_question

    python = _fill_with_placeholders("python")
    make_game_question(make_game(python), 0, python.questions.first())

    with pytest.raises(CommandError, match="oyunlarda kullanılmış"):
        run("seed_questions", category=["python"])


def test_real_questions_are_never_replaced():
    run("seed_questions", category=["python"])
    Question.objects.filter(category__slug="python").update(text="Admin'de düzenlendi")

    run("seed_questions", category=["python"], if_empty=True)

    assert Question.objects.filter(text="Admin'de düzenlendi").count() == C.POOL_SIZE_PER_CATEGORY


# --- check_questions ------------------------------------------------------------


def test_check_passes_after_seed():
    run("seed_questions")

    out, err = run("check_questions")

    assert "python: 40 soru, geçerli." in out
    assert f"{NO_BANK_SLUG}: pasif, atlandı" in out
    assert "Soru havuzu geçerli." in out
    assert err == ""


def test_check_fails_on_wrong_question_count():
    run("seed_questions", category=["python"])
    Question.objects.filter(category__slug="python").first().delete()

    with pytest.raises(CommandError, match="39 aktif soru"):
        run("check_questions")


def test_check_fails_without_correct_choice():
    run("seed_questions", category=["python"])
    question = Question.objects.first()
    question.choices.update(is_correct=False)

    with pytest.raises(CommandError, match="0 doğru şıklı"):
        run("check_questions")


def test_check_fails_with_three_choices():
    run("seed_questions", category=["python"])
    question = Question.objects.first()
    question.choices.filter(is_correct=False).first().delete()

    with pytest.raises(CommandError, match="3 şıklı"):
        run("check_questions")


def test_check_warns_on_placeholders_and_strict_fails(settings):
    settings.DEBUG = True
    run("seed_questions", placeholders=True)

    _, err = run("check_questions")
    assert f"{NO_BANK_SLUG}: 40 yer tutucu soru var." in err

    with pytest.raises(CommandError, match="yer tutucu"):
        run("check_questions", strict=True)


def test_check_warns_on_difficulty_mix():
    run("seed_questions", category=["python"])
    Question.objects.filter(difficulty=1).update(difficulty=2)

    _, err = run("check_questions")

    assert "zorluk dağılımı" in err


@pytest.mark.all_banks
def test_full_bank_passes_strict_check():
    run("seed_questions")

    out, err = run("check_questions", strict=True)

    assert Category.objects.filter(is_active=True).count() == len(ALL_SLUGS)
    assert Question.objects.count() == C.POOL_SIZE_PER_CATEGORY * len(ALL_SLUGS)
    assert "Soru havuzu geçerli." in out
    assert err == ""
