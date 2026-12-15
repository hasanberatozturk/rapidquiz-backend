"""Request validation and response shapes; they also define the OpenAPI contract."""

from rest_framework import serializers

from apps.quiz import constants as C
from apps.quiz.models import Category, ClientType

# --- Categories -------------------------------------------------------------------


class CategorySerializer(serializers.ModelSerializer):
    question_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Category
        fields = ["id", "slug", "name", "icon", "color", "question_count"]


class LeaderboardEntrySerializer(serializers.Serializer):
    rank = serializers.IntegerField()
    nickname = serializers.CharField()
    points = serializers.IntegerField()
    correct_count = serializers.IntegerField()


class LeaderboardSerializer(serializers.Serializer):
    category = serializers.CharField()
    results = LeaderboardEntrySerializer(many=True)


# --- Games --------------------------------------------------------------------------


class GameStartRequestSerializer(serializers.Serializer):
    category = serializers.SlugField(max_length=40)
    client_type = serializers.ChoiceField(choices=ClientType.choices, default=ClientType.WEB)
    exclude_question_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        default=list,
        max_length=2 * C.QUESTIONS_PER_GAME,
        help_text="Cihazda saklanan son oyunun soru kimlikleri (question_ids).",
    )


class GameStartResponseSerializer(serializers.Serializer):
    game_id = serializers.UUIDField()
    play_token = serializers.CharField()
    total_questions = serializers.IntegerField()
    time_limit_ms = serializers.IntegerField()
    question_ids = serializers.ListField(
        child=serializers.IntegerField(),
        help_text="Sonraki oyunda exclude_question_ids olarak gönderilecek kimlikler.",
    )


class ChoiceSerializer(serializers.Serializer):
    id = serializers.IntegerField(
        help_text="Bu oyundaki şık sırası (1-4), veritabanı kimliği değil."
    )
    text = serializers.CharField()


class QuestionSerializer(serializers.Serializer):
    text = serializers.CharField()
    code_snippet = serializers.CharField(allow_null=True)
    choices = ChoiceSerializer(many=True)


class CurrentQuestionSerializer(serializers.Serializer):
    finished = serializers.BooleanField()
    position = serializers.IntegerField(allow_null=True)
    total_questions = serializers.IntegerField()
    time_limit_ms = serializers.IntegerField()
    remaining_ms = serializers.IntegerField(allow_null=True)
    question = QuestionSerializer(allow_null=True)


class AnswerRequestSerializer(serializers.Serializer):
    position = serializers.IntegerField(min_value=0, max_value=C.QUESTIONS_PER_GAME - 1)
    choice_id = serializers.IntegerField(
        allow_null=True,
        required=False,
        default=None,
        help_text="Seçilen şıkkın id'si; null ya da boş = cevap verilmedi.",
    )


class AnswerResponseSerializer(serializers.Serializer):
    position = serializers.IntegerField()
    is_correct = serializers.BooleanField()
    timed_out = serializers.BooleanField()
    correct_choice_id = serializers.IntegerField()
    points = serializers.IntegerField()
    total_score = serializers.IntegerField()
    finished = serializers.BooleanField()


class GameResultSerializer(serializers.Serializer):
    category = serializers.CharField(source="category_slug")
    status = serializers.CharField()
    total_score = serializers.IntegerField()
    correct_count = serializers.IntegerField()
    total_questions = serializers.IntegerField()
    total_time_ms = serializers.IntegerField()
    avg_time_ms = serializers.IntegerField()
    can_submit = serializers.BooleanField()
    nickname = serializers.CharField(allow_null=True)
    rank = serializers.IntegerField(allow_null=True)


class SubmitRequestSerializer(serializers.Serializer):
    # Length and content rules live in services.nickname; this only bounds the input.
    nickname = serializers.CharField(max_length=100, trim_whitespace=False)


class SubmitResponseSerializer(serializers.Serializer):
    rank = serializers.IntegerField()
    score = serializers.IntegerField()
    nickname = serializers.CharField()


class ErrorDetailSerializer(serializers.Serializer):
    code = serializers.CharField()
    message = serializers.CharField()
    details = serializers.DictField(required=False)


class ErrorSerializer(serializers.Serializer):
    error = ErrorDetailSerializer()
