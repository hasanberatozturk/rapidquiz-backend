"""Nickname rules and the blocked word filter (docs §6, §8)."""

import pytest

from apps.quiz.exceptions import InvalidNickname
from apps.quiz.models import BlockedWord
from apps.quiz.services.nickname import clean_nickname, contains_blocked_word

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ("  Ali   Veli ", "Ali Veli"),
        ("Işık", "Işık"),
        ("Gökçe_99", "Gökçe_99"),
        ("a.b-c", "a.b-c"),
        ("Koç", "Koç"),
        ("ab", "ab"),
        ("x" * 15, "x" * 15),
    ],
)
def test_valid_nicknames(raw, clean):
    assert clean_nickname(raw) == clean


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "a",
        "   a   ",
        "x" * 16,
        "<b>ali</b>",
        "ali<script>",
        "a&b",
        'ali"',
        "ali😀",
        "a\u0000b",
    ],
)
def test_invalid_nicknames(raw):
    with pytest.raises(InvalidNickname):
        clean_nickname(raw)


@pytest.mark.parametrize(
    "raw",
    ["amk", "AmK", "4mk", "a m k", "Orospu", "xOrospux", "siktir123", "Oç", "FUCKER", "admin"],
)
def test_blocked_words_from_initial_list(raw):
    with pytest.raises(InvalidNickname, match="kullanılamaz"):
        clean_nickname(raw)


@pytest.mark.parametrize("raw", ["Işık", "Koç", "Samsun", "Aksaray", "Gökhan", "Kamil"])
def test_innocent_words_pass(raw):
    assert clean_nickname(raw) == raw


def test_admin_can_add_and_disable_words():
    BlockedWord.objects.create(word="muz")
    with pytest.raises(InvalidNickname):
        clean_nickname("Muz")

    BlockedWord.objects.filter(word="muz").update(is_active=False)
    assert clean_nickname("Muz") == "Muz"


def test_short_words_match_whole_words_only():
    assert contains_blocked_word("sik", ["sik"])
    assert contains_blocked_word("ali sik", ["sik"])
    assert not contains_blocked_word("Işık", ["sik"])
    assert contains_blocked_word("Işıkçı orospu", ["orospu"])
