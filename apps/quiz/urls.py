"""Quiz endpoints under /api/v1/ (docs §7)."""

from django.urls import path

from . import views

app_name = "quiz"

urlpatterns = [
    path("categories/", views.CategoryListView.as_view(), name="categories"),
    path(
        "categories/<slug:slug>/leaderboard/",
        views.LeaderboardView.as_view(),
        name="leaderboard",
    ),
    path("games/", views.GameStartView.as_view(), name="game-start"),
    path("games/<uuid:game_id>/current/", views.GameCurrentView.as_view(), name="game-current"),
    path("games/<uuid:game_id>/answer/", views.GameAnswerView.as_view(), name="game-answer"),
    path("games/<uuid:game_id>/result/", views.GameResultView.as_view(), name="game-result"),
    path("games/<uuid:game_id>/submit/", views.GameSubmitView.as_view(), name="game-submit"),
]
