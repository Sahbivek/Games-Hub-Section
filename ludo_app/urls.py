from django.urls import path

from . import views

app_name = "ludo"

urlpatterns = [
    path("", views.ludo_lobby_view, name="lobby"),
    path("quick-match/", views.quick_match_view, name="quick_match"),
    path("create-private/", views.create_private_room_view, name="create_private"),
    path("join/", views.join_room_view, name="join_room"),
    path("play/<str:code>/", views.ludo_room_view, name="room"),
    path("bot/", views.ludo_bot_view, name="bot"),
    path("leaderboard/", views.ludo_leaderboard_view, name="leaderboard"),
    path("rewards/", views.ludo_rewards_view, name="rewards"),
    path("rules/", views.ludo_rules_view, name="rules"),
]
