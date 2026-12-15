"""Nickname cleaning and filtering (docs §6, §8).

- Surrounding whitespace is trimmed, inner runs of whitespace become one space.
- 2-15 characters; letters (any language), digits, space, ``_ - .`` only, so
  HTML can never get in.
- No blocked word (admin-editable ``BlockedWord`` table). Matching ignores case,
  Turkish letters (ş -> s ...) and simple leetspeak (4 -> a, 0 -> o ...).
  Words of up to 3 letters must match a whole word ("sik" blocks "sik" but not
  "Işık"); longer words also match inside the nickname.
"""

import re

from apps.quiz import constants as C
from apps.quiz.exceptions import InvalidNickname
from apps.quiz.models import BlockedWord

_ALLOWED = re.compile(r"^[\w .\-]+$")
_WHITESPACE = re.compile(r"\s+")
_NON_LETTERS = re.compile(r"[^a-z]+")
SHORT_WORD_MAX = 3

_TURKISH = str.maketrans(
    {"ı": "i", "İ": "i", "ş": "s", "Ş": "s", "ç": "c", "Ç": "c",
     "ğ": "g", "Ğ": "g", "ö": "o", "Ö": "o", "ü": "u", "Ü": "u"}
)  # fmt: skip
_LEET = str.maketrans(
    {"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"}
)


def normalize(text: str) -> str:
    """Lower-case ASCII letters only; everything else becomes a word separator."""
    return text.translate(_TURKISH).lower().translate(_LEET)


def _words(text: str) -> list[str]:
    return [w for w in _NON_LETTERS.split(normalize(text)) if w]


def contains_blocked_word(nickname: str, blocked: list[str]) -> bool:
    words = _words(nickname)
    joined = "".join(words)
    for raw in blocked:
        word = "".join(_words(raw))
        if not word:
            continue
        if len(word) <= SHORT_WORD_MAX:
            # Whole word, or the whole nickname spelled out ("a m k", "a.m.k").
            if word in words or joined == word:
                return True
        elif word in joined:
            return True
    return False


def clean_nickname(raw: str) -> str:
    nickname = _WHITESPACE.sub(" ", (raw or "").strip())
    if not C.NICKNAME_MIN_LENGTH <= len(nickname) <= C.NICKNAME_MAX_LENGTH:
        raise InvalidNickname(
            f"Takma ad {C.NICKNAME_MIN_LENGTH}-{C.NICKNAME_MAX_LENGTH} karakter olmalı."
        )
    if not _ALLOWED.match(nickname):
        raise InvalidNickname("Takma ad yalnızca harf, rakam, boşluk ve _ - . içerebilir.")
    blocked = list(BlockedWord.objects.filter(is_active=True).values_list("word", flat=True))
    if contains_blocked_word(nickname, blocked):
        raise InvalidNickname("Bu takma ad kullanılamaz.")
    return nickname
