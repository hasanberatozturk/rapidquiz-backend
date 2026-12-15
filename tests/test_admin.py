"""Admin: questions are created with exactly 4 choices and exactly 1 correct."""

import pytest
from django.urls import reverse

from apps.quiz.models import Question
from tests.factories import make_category, make_game, make_question, make_score

pytestmark = pytest.mark.django_db

ADD_URL = reverse("admin:quiz_question_add")


def question_form(category, choices, correct):
    data = {
        "category": category.pk,
        "text": "Python'da listeyi ters çeviren metot hangisidir?",
        "code_snippet": "",
        "difficulty": 1,
        "is_active": "on",
        "choices-TOTAL_FORMS": str(len(choices)),
        "choices-INITIAL_FORMS": "0",
        "choices-MIN_NUM_FORMS": "4",
        "choices-MAX_NUM_FORMS": "4",
    }
    for i, text in enumerate(choices):
        data[f"choices-{i}-text"] = text
        if i in correct:
            data[f"choices-{i}-is_correct"] = "on"
    return data


def errors_of(response) -> str:
    """Formset-level and per-choice errors of the choices inline, as one string."""
    formset = response.context["inline_admin_formsets"][0].formset
    messages = [str(e) for e in formset.non_form_errors()]
    for form_errors in formset.errors:
        messages.extend(str(e) for errors in form_errors.values() for e in errors)
    return " ".join(messages)


def test_valid_question_is_saved(admin_client):
    category = make_category()

    response = admin_client.post(
        ADD_URL, question_form(category, ["reverse()", "sort()", "pop()", "copy()"], {0})
    )

    assert response.status_code == 302
    question = Question.objects.get()
    assert question.choices.count() == 4
    assert question.choices.get(is_correct=True).text == "reverse()"


@pytest.mark.parametrize(
    ("choices", "correct", "message"),
    [
        (["a", "b", "c", "d"], set(), "tam 1 doğru"),
        (["a", "b", "c", "d"], {0, 1}, "tam 1 doğru"),
        # The 4th choice is one of the required minimum forms, so its text is required.
        (["a", "b", "c", ""], {0}, "zorunlu"),
        (["a", "b", "c", "A"], {0}, "farklı"),
    ],
)
def test_invalid_choices_are_rejected(admin_client, choices, correct, message):
    category = make_category()

    response = admin_client.post(ADD_URL, question_form(category, choices, correct))

    assert response.status_code == 200
    assert not Question.objects.exists()
    assert message in errors_of(response)


@pytest.mark.parametrize(
    "url_name",
    [
        "admin:quiz_category_changelist",
        "admin:quiz_question_changelist",
        "admin:quiz_game_changelist",
        "admin:quiz_score_changelist",
        "admin:quiz_blockedword_changelist",
    ],
)
def test_changelists_render(admin_client, url_name):
    make_question()
    make_score()

    assert admin_client.get(reverse(url_name)).status_code == 200


def test_existing_question_change_page_renders(admin_client):
    question = make_question()

    response = admin_client.get(reverse("admin:quiz_question_change", args=[question.pk]))

    assert response.status_code == 200


def test_game_is_read_only(admin_client):
    game = make_game()

    assert admin_client.get(reverse("admin:quiz_game_add")).status_code == 403
    response = admin_client.get(reverse("admin:quiz_game_change", args=[game.pk]))
    assert response.status_code == 200
    assert b"play_token_hash" not in response.content
