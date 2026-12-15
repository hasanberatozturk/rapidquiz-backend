"""Game errors. Each has a stable ``code`` clients switch on (docs §7)."""

from rest_framework import status

from apps.core.exceptions import ApiError


class CategoryNotFound(ApiError):
    status_code = status.HTTP_404_NOT_FOUND
    default_code = "category_not_found"
    default_detail = "Kategori bulunamadı."


class CategoryUnavailable(ApiError):
    status_code = status.HTTP_409_CONFLICT
    default_code = "category_unavailable"
    default_detail = "Bu kategoride şu an oyun başlatılamıyor."


class GameNotFound(ApiError):
    status_code = status.HTTP_404_NOT_FOUND
    default_code = "game_not_found"
    default_detail = "Oyun bulunamadı."


class GameExpired(ApiError):
    status_code = status.HTTP_410_GONE
    default_code = "game_expired"
    default_detail = "Oyunun süresi doldu."


class GameFinished(ApiError):
    status_code = status.HTTP_409_CONFLICT
    default_code = "game_finished"
    default_detail = "Oyun bitti."


class GameNotFinished(ApiError):
    status_code = status.HTTP_409_CONFLICT
    default_code = "game_not_finished"
    default_detail = "Oyun henüz bitmedi."


class AlreadyAnswered(ApiError):
    status_code = status.HTTP_409_CONFLICT
    default_code = "already_answered"
    default_detail = "Bu soru zaten cevaplandı."


class WrongPosition(ApiError):
    status_code = status.HTTP_409_CONFLICT
    default_code = "wrong_position"
    default_detail = "Sıradaki soru bu değil."


class QuestionNotServed(ApiError):
    status_code = status.HTTP_409_CONFLICT
    default_code = "question_not_served"
    default_detail = "Soru henüz gösterilmedi."


class InvalidChoice(ApiError):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "invalid_choice"
    default_detail = "Geçersiz şık."


class InvalidNickname(ApiError):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "invalid_nickname"
    default_detail = "Geçersiz takma ad."


class AlreadySubmitted(ApiError):
    status_code = status.HTTP_409_CONFLICT
    default_code = "already_submitted"
    default_detail = "Bu oyunun skoru zaten kaydedildi."


class ScoreRejected(ApiError):
    status_code = status.HTTP_409_CONFLICT
    default_code = "score_rejected"
    default_detail = "Bu oyunun skoru tabloya yazılamaz."
