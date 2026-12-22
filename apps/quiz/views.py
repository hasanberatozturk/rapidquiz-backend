"""Thin API views (docs §7): validate input, call a service, shape the output."""

from dataclasses import asdict

from django.db.models import Count, Q
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.throttling import ClientIPScopedRateThrottle
from apps.quiz import constants as C
from apps.quiz.authentication import GameTokenAuthentication, HasGameToken
from apps.quiz.exceptions import CategoryNotFound
from apps.quiz.models import Category
from apps.quiz.serializers import (
    AnswerRequestSerializer,
    AnswerResponseSerializer,
    CategorySerializer,
    CurrentQuestionSerializer,
    ErrorSerializer,
    GameResultSerializer,
    GameStartRequestSerializer,
    GameStartResponseSerializer,
    LeaderboardSerializer,
    SubmitRequestSerializer,
    SubmitResponseSerializer,
)
from apps.quiz.services import game_flow, leaderboard

LEADERBOARD_CACHE_CONTROL = f"public, max-age={leaderboard.CACHE_SECONDS}"


def errors(*codes: int) -> dict:
    return {code: OpenApiResponse(ErrorSerializer) for code in codes}


# --- Categories -------------------------------------------------------------------


class CategoryListView(APIView):
    @extend_schema(
        operation_id="categories_list",
        summary="Kategori listesi",
        responses={200: CategorySerializer(many=True)},
    )
    def get(self, request):
        categories = (
            Category.objects.filter(is_active=True)
            .annotate(question_count=Count("questions", filter=Q(questions__is_active=True)))
            .order_by("id")
        )
        return Response(CategorySerializer(categories, many=True).data)


class LeaderboardView(APIView):
    @extend_schema(
        operation_id="categories_leaderboard",
        summary="Kategorinin ilk 10'u",
        responses={200: LeaderboardSerializer, **errors(404)},
    )
    def get(self, request, slug: str):
        if not Category.objects.filter(slug=slug, is_active=True).exists():
            raise CategoryNotFound()
        results = [
            {
                "rank": rank,
                "nickname": score.nickname,
                "points": score.points,
                "correct_count": score.correct_count,
            }
            for rank, score in enumerate(leaderboard.top_scores(slug), start=1)
        ]
        response = Response(LeaderboardSerializer({"category": slug, "results": results}).data)
        response["Cache-Control"] = LEADERBOARD_CACHE_CONTROL
        return response


# --- Games --------------------------------------------------------------------------


class GameView(APIView):
    """Game endpoints are never cached (docs §7)."""

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "no-store"
        return response


class TokenGameView(GameView):
    authentication_classes = [GameTokenAuthentication]
    permission_classes = [HasGameToken]


class GameStartView(GameView):
    throttle_classes = [ClientIPScopedRateThrottle]
    throttle_scope = "game_start"

    @extend_schema(
        operation_id="games_start",
        summary="Oyun başlat",
        description="Havuzdan 20 soru seçip sabitler. play_token sonraki isteklerde "
        "`Authorization: Game <play_token>` olarak gönderilir.",
        request=GameStartRequestSerializer,
        responses={201: GameStartResponseSerializer, **errors(400, 404, 409, 429)},
    )
    def post(self, request):
        data = GameStartRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        game, token = game_flow.start_game(
            category_slug=data.validated_data["category"],
            client_type=data.validated_data["client_type"],
            exclude_question_ids=data.validated_data["exclude_question_ids"],
        )
        body = {
            "game_id": game.id,
            "play_token": token,
            "total_questions": C.QUESTIONS_PER_GAME,
            "time_limit_ms": C.TIME_LIMIT_MS,
            "question_ids": list(
                game.game_questions.order_by("position").values_list("question_id", flat=True)
            ),
        }
        return Response(GameStartResponseSerializer(body).data, status=status.HTTP_201_CREATED)


class GameCurrentView(TokenGameView):
    @extend_schema(
        operation_id="games_current",
        summary="Geçerli soru",
        description="Sorunun süresi ilk çağrıda başlar; tekrar çağrılırsa aynı soru ve kalan "
        "süre döner. Doğru cevap hiç dönmez. Oyun bittiyse finished=true döner.",
        responses={200: CurrentQuestionSerializer, **errors(401, 404, 410)},
    )
    def get(self, request, game_id):
        state = game_flow.get_current(game_id, request.auth)
        q = state.question
        body = {
            "finished": state.finished,
            "position": q.position if q else None,
            "total_questions": C.QUESTIONS_PER_GAME,
            "time_limit_ms": C.TIME_LIMIT_MS,
            "remaining_ms": q.remaining_ms if q else None,
            "question": (
                {
                    "text": q.text,
                    "code_snippet": q.code_snippet or None,
                    "choices": [asdict(c) for c in q.choices],
                }
                if q
                else None
            ),
        }
        return Response(CurrentQuestionSerializer(body).data)


class GameAnswerView(TokenGameView):
    @extend_schema(
        operation_id="games_answer",
        summary="Cevap gönder",
        description="Puan istemciden alınmaz; süre sunucu saatiyle ölçülür. "
        "5,5 sn'den sonra gelen cevap boş sayılır (timed_out=true).",
        request=AnswerRequestSerializer,
        responses={200: AnswerResponseSerializer, **errors(400, 401, 404, 409, 410)},
    )
    def post(self, request, game_id):
        data = AnswerRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        result = game_flow.submit_answer(
            game_id,
            request.auth,
            position=data.validated_data["position"],
            choice_id=data.validated_data["choice_id"],
        )
        return Response(AnswerResponseSerializer(asdict(result)).data)


class GameResultView(TokenGameView):
    @extend_schema(
        operation_id="games_result",
        summary="Oyun özeti",
        responses={200: GameResultSerializer, **errors(401, 404, 409, 410)},
    )
    def get(self, request, game_id):
        result = game_flow.get_result(game_id, request.auth)
        return Response(GameResultSerializer(result).data)


class GameSubmitView(TokenGameView):
    throttle_classes = [ClientIPScopedRateThrottle]
    throttle_scope = "game_submit"

    @extend_schema(
        operation_id="games_submit",
        summary="Takma adla skoru kaydet",
        request=SubmitRequestSerializer,
        responses={201: SubmitResponseSerializer, **errors(400, 401, 404, 409, 410, 429)},
    )
    def post(self, request, game_id):
        data = SubmitRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        result = game_flow.submit_score(
            game_id, request.auth, nickname=data.validated_data["nickname"]
        )
        return Response(
            SubmitResponseSerializer(asdict(result)).data, status=status.HTTP_201_CREATED
        )
