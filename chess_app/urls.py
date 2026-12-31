from django.urls import path

from . import views

app_name = "chess"

urlpatterns = [
    path("", views.home_view, name="home"),
    path("play/", views.play_lobby_view, name="play"),
    path("play/create/", views.create_game_view, name="create_game"),
    path("play/challenge/", views.challenge_player_view, name="challenge_player"),
    path("play/join/", views.join_by_code_view, name="join_by_code"),
    path("game/<str:code>/", views.game_room_view, name="game_room"),
    path("game/<str:code>/pgn/", views.game_pgn_download, name="game_pgn"),
    path("train/", views.train_view, name="train"),
    path("puzzles/", views.puzzles_view, name="puzzles"),
    path("learn/", views.learn_view, name="learn"),
    path("watch/", views.watch_view, name="watch"),
    path("community/", views.community_view, name="community"),
    path("help/", views.help_view, name="help"),
]
