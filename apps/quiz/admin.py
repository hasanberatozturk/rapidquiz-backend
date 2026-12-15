"""Django admin: questions are managed here (docs §1); games and scores are for inspection."""

from django.contrib import admin
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.forms.models import BaseInlineFormSet

from . import constants as C
from .models import BlockedWord, Category, Choice, Game, GameQuestion, Question, Score


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "color", "is_active", "active_question_count"]
    list_editable = ["is_active"]
    prepopulated_fields = {"slug": ["name"]}

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .annotate(_active_questions=Count("questions", filter=Q(questions__is_active=True)))
        )

    @admin.display(description="aktif soru", ordering="_active_questions")
    def active_question_count(self, obj: Category) -> str:
        return f"{obj._active_questions}/{C.POOL_SIZE_PER_CATEGORY}"


class ChoiceInlineFormSet(BaseInlineFormSet):
    """Exactly CHOICES_PER_QUESTION choices, exactly one of them correct."""

    def clean(self) -> None:
        super().clean()
        if any(self.errors):
            return
        kept = [
            form
            for form in self.forms
            if form.cleaned_data and not form.cleaned_data.get("DELETE", False)
        ]
        if len(kept) != C.CHOICES_PER_QUESTION:
            raise ValidationError(f"Her soruda tam {C.CHOICES_PER_QUESTION} şık olmalı.")
        correct = sum(1 for form in kept if form.cleaned_data.get("is_correct"))
        if correct != 1:
            raise ValidationError("Her soruda tam 1 doğru şık işaretlenmeli.")
        texts = [form.cleaned_data["text"].strip().casefold() for form in kept]
        if len(set(texts)) != len(texts):
            raise ValidationError("Şıkların metinleri birbirinden farklı olmalı.")


class ChoiceInline(admin.TabularInline):
    model = Choice
    formset = ChoiceInlineFormSet
    extra = C.CHOICES_PER_QUESTION
    min_num = C.CHOICES_PER_QUESTION
    max_num = C.CHOICES_PER_QUESTION
    can_delete = False

    def get_extra(self, request, obj=None, **kwargs) -> int:
        return 0 if obj else C.CHOICES_PER_QUESTION


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ["short_text", "category", "difficulty", "is_active"]
    list_filter = ["category", "difficulty", "is_active"]
    list_editable = ["is_active"]
    search_fields = ["text", "code_snippet", "choices__text"]
    list_select_related = ["category"]
    inlines = [ChoiceInline]
    save_on_top = True

    @admin.display(description="soru", ordering="text")
    def short_text(self, obj: Question) -> str:
        return obj.text if len(obj.text) <= 80 else obj.text[:77] + "..."


class GameQuestionInline(admin.TabularInline):
    model = GameQuestion
    fields = [
        "position",
        "question",
        "served_at",
        "answered_at",
        "choice",
        "is_correct",
        "elapsed_ms",
        "points",
    ]
    readonly_fields = fields
    extra = 0
    can_delete = False
    show_change_link = False

    def has_add_permission(self, request, obj=None) -> bool:
        return False


class ReadOnlyAdminMixin:
    """Games and their answers are written only by the API."""

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False


@admin.register(Game)
class GameAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = [
        "id",
        "category",
        "status",
        "current_index",
        "total_score",
        "is_suspicious",
        "client_type",
        "started_at",
    ]
    list_filter = ["status", "category", "client_type", "is_suspicious"]
    list_select_related = ["category"]
    date_hierarchy = "started_at"
    exclude = ["play_token_hash"]
    inlines = [GameQuestionInline]


@admin.register(Score)
class ScoreAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    # Deleting stays allowed so an offensive nickname can be removed.
    list_display = [
        "nickname",
        "category",
        "points",
        "correct_count",
        "total_time_ms",
        "created_at",
    ]
    list_filter = ["category"]
    search_fields = ["nickname"]
    list_select_related = ["category"]


@admin.register(BlockedWord)
class BlockedWordAdmin(admin.ModelAdmin):
    list_display = ["word", "is_active"]
    list_editable = ["is_active"]
    search_fields = ["word"]
