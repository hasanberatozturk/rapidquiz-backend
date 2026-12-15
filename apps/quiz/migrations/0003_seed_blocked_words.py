"""Initial nickname blocklist (decision 2026-12-15: short TR + EN list, editable in admin).

Matching is case-, Turkish-letter- and leetspeak-insensitive; words of up to 3
letters only match whole words (see apps/quiz/services/nickname.py).
"""

from django.db import migrations

WORDS = [
    # Turkish
    "amk", "aq", "amcık", "amına", "orospu", "piç", "siktir", "sikerim", "sikik",
    "sik", "yarrak", "yarak", "göt", "götveren", "pezevenk", "kahpe", "ibne",
    "gavat", "yavşak", "şerefsiz", "puşt", "oç", "kaltak", "dalyarak", "sürtük",
    # English
    "fuck", "fck", "shit", "bitch", "cunt", "asshole", "bastard", "whore", "slut",
    "pussy", "motherfucker", "nigger", "nigga", "faggot", "retard",
    # Impersonation of staff
    "admin", "moderator",
]  # fmt: skip


def add_words(apps, schema_editor):
    BlockedWord = apps.get_model("quiz", "BlockedWord")
    existing = {w.lower() for w in BlockedWord.objects.values_list("word", flat=True)}
    BlockedWord.objects.bulk_create(
        BlockedWord(word=word) for word in WORDS if word.lower() not in existing
    )


def remove_words(apps, schema_editor):
    BlockedWord = apps.get_model("quiz", "BlockedWord")
    BlockedWord.objects.filter(word__in=WORDS).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("quiz", "0002_score_ordering_id"),
    ]

    operations = [
        migrations.RunPython(add_words, remove_words),
    ]
