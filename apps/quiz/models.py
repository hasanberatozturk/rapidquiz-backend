"""Quiz models (docs §6).

Correct answers live only here, on the server. A game is a fixed list of 20
questions (``GameQuestion``); each answer is one ``GameQuestion`` row, and the
leaderboard reads ``Score``.
"""

import uuid

from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

from . import constants as C


class Category(models.Model):
    id = models.SmallAutoField(primary_key=True)
    slug = models.SlugField("kısa ad", max_length=40, unique=True)
    name = models.CharField("ad", max_length=80)
    icon = models.CharField("simge", max_length=40, blank=True)
    color = models.CharField("renk", max_length=20, blank=True, help_text="Örn. #3B82F6")
    is_active = models.BooleanField("aktif", default=True)

    class Meta:
        ordering = ["id"]
        verbose_name = "kategori"
        verbose_name_plural = "kategoriler"

    def __str__(self) -> str:
        return self.name


class Difficulty(models.IntegerChoices):
    EASY = 1, "Kolay"
    MEDIUM = 2, "Orta"
    HARD = 3, "Zor"


class Question(models.Model):
    id = models.AutoField(primary_key=True)
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="questions",
        verbose_name="kategori",
        db_index=False,  # covered by question_pool_idx
    )
    text = models.TextField("soru metni")
    code_snippet = models.TextField("kod parçası", blank=True, default="")
    difficulty = models.PositiveSmallIntegerField("zorluk", choices=Difficulty.choices)
    is_active = models.BooleanField("aktif", default=True)

    class Meta:
        ordering = ["category_id", "id"]
        verbose_name = "soru"
        verbose_name_plural = "sorular"
        indexes = [
            models.Index(fields=["category", "is_active", "difficulty"], name="question_pool_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(difficulty__in=Difficulty.values), name="question_difficulty_valid"
            ),
        ]

    def __str__(self) -> str:
        return self.text[:60]


class Choice(models.Model):
    id = models.AutoField(primary_key=True)
    question = models.ForeignKey(
        Question, on_delete=models.CASCADE, related_name="choices", verbose_name="soru"
    )
    text = models.CharField("şık", max_length=C.CHOICE_TEXT_MAX_LENGTH)
    is_correct = models.BooleanField("doğru", default=False)

    class Meta:
        ordering = ["question_id", "id"]
        verbose_name = "şık"
        verbose_name_plural = "şıklar"
        constraints = [
            # At most one correct choice per question; "at least one" and
            # "exactly four" are checked by the admin form and check_questions.
            models.UniqueConstraint(
                fields=["question"],
                condition=Q(is_correct=True),
                name="choice_one_correct_per_question",
            ),
        ]

    def __str__(self) -> str:
        return self.text


class GameStatus(models.TextChoices):
    STARTED = "started", "Başladı"
    IN_PROGRESS = "in_progress", "Devam ediyor"
    FINISHED = "finished", "Bitti"
    SUBMITTED = "submitted", "Kaydedildi"
    EXPIRED = "expired", "Süresi doldu"


class ClientType(models.TextChoices):
    WEB = "web", "Web"
    IOS = "ios", "iOS"
    ANDROID = "android", "Android"


class Game(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="games", verbose_name="kategori"
    )
    # SHA-256 of the play token; the token itself is never stored (docs §8).
    play_token_hash = models.CharField(max_length=64, unique=True, editable=False)
    status = models.CharField(
        "durum", max_length=20, choices=GameStatus.choices, default=GameStatus.STARTED
    )
    current_index = models.PositiveSmallIntegerField("geçerli soru", default=0)
    total_score = models.PositiveIntegerField("toplam puan", default=0)
    is_suspicious = models.BooleanField("şüpheli", default=False)
    client_type = models.CharField(
        "istemci", max_length=10, choices=ClientType.choices, default=ClientType.WEB
    )
    started_at = models.DateTimeField("başlangıç", auto_now_add=True)
    finished_at = models.DateTimeField("bitiş", null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]
        verbose_name = "oyun"
        verbose_name_plural = "oyunlar"
        indexes = [
            # expire_games: unfinished games older than GAME_TTL.
            models.Index(fields=["status", "started_at"], name="game_status_started_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=GameStatus.values), name="game_status_valid"
            ),
            models.CheckConstraint(
                condition=Q(client_type__in=ClientType.values), name="game_client_type_valid"
            ),
            # current_index == QUESTIONS_PER_GAME once every question is answered.
            models.CheckConstraint(
                condition=Q(current_index__lte=C.QUESTIONS_PER_GAME),
                name="game_current_index_range",
            ),
            models.CheckConstraint(
                condition=Q(total_score__lte=C.MAX_GAME_SCORE), name="game_total_score_range"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.category} · {self.get_status_display()} · {self.id}"


class GameQuestion(models.Model):
    game = models.ForeignKey(
        Game,
        on_delete=models.CASCADE,
        related_name="game_questions",
        verbose_name="oyun",
        db_index=False,  # covered by game_question_unique_position
    )
    position = models.PositiveSmallIntegerField("sıra")
    question = models.ForeignKey(
        Question, on_delete=models.PROTECT, related_name="+", verbose_name="soru"
    )
    served_at = models.DateTimeField("gönderildi", null=True, blank=True)
    answered_at = models.DateTimeField("cevaplandı", null=True, blank=True)
    # Null after answering means the time ran out.
    choice = models.ForeignKey(
        Choice,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="seçilen şık",
    )
    is_correct = models.BooleanField("doğru", null=True, blank=True)
    elapsed_ms = models.PositiveIntegerField("süre (ms)", null=True, blank=True)
    points = models.PositiveSmallIntegerField("puan", default=0)

    class Meta:
        ordering = ["game_id", "position"]
        verbose_name = "oyun sorusu"
        verbose_name_plural = "oyun soruları"
        constraints = [
            models.UniqueConstraint(
                fields=["game", "position"], name="game_question_unique_position"
            ),
            models.UniqueConstraint(
                fields=["game", "question"], name="game_question_unique_question"
            ),
            models.CheckConstraint(
                condition=Q(position__lt=C.QUESTIONS_PER_GAME),
                name="game_question_position_range",
            ),
            models.CheckConstraint(
                condition=Q(points__lte=C.MAX_POINTS_PER_QUESTION),
                name="game_question_points_range",
            ),
            # A selected choice or a result only exists once the question is answered.
            models.CheckConstraint(
                condition=Q(answered_at__isnull=False)
                | Q(choice__isnull=True, is_correct__isnull=True, elapsed_ms__isnull=True),
                name="game_question_answer_consistent",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.game_id} #{self.position + 1}"


class Score(models.Model):
    game = models.OneToOneField(
        Game, on_delete=models.PROTECT, related_name="score", verbose_name="oyun"
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="scores",
        verbose_name="kategori",
        db_index=False,  # covered by score_leaderboard_idx
    )
    nickname = models.CharField("takma ad", max_length=C.NICKNAME_MAX_LENGTH)
    points = models.PositiveIntegerField("puan")
    correct_count = models.PositiveSmallIntegerField("doğru sayısı")
    total_time_ms = models.PositiveIntegerField("toplam süre (ms)")
    created_at = models.DateTimeField("kayıt zamanı", auto_now_add=True)

    class Meta:
        # Tie-break order (docs §4): points, then lower total time, then older first
        # (id settles scores created in the same instant).
        ordering = ["category_id", "-points", "total_time_ms", "created_at", "id"]
        verbose_name = "skor"
        verbose_name_plural = "skorlar"
        indexes = [
            models.Index(
                "category",
                models.F("points").desc(),
                "total_time_ms",
                "created_at",
                "id",
                name="score_leaderboard_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(points__lte=C.MAX_GAME_SCORE), name="score_points_range"
            ),
            models.CheckConstraint(
                condition=Q(correct_count__lte=C.QUESTIONS_PER_GAME),
                name="score_correct_count_range",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.nickname} · {self.points}"


class BlockedWord(models.Model):
    """Words a nickname may not contain; editable from the admin (decision 2026-12-15)."""

    word = models.CharField("kelime", max_length=50)
    is_active = models.BooleanField("aktif", default=True)

    class Meta:
        ordering = ["word"]
        verbose_name = "yasaklı kelime"
        verbose_name_plural = "yasaklı kelimeler"
        constraints = [
            models.UniqueConstraint(Lower("word"), name="blocked_word_unique_ci"),
        ]

    def __str__(self) -> str:
        return self.word
