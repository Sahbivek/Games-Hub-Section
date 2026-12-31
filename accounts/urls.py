from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("signup/", views.signup_view, name="signup"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("verify/", views.verify_contact_view, name="verify_contact"),
    path("profile/", views.profile_view, name="profile"),
    path("player/<str:username>/", views.player_detail_view, name="player_detail"),
    path("api/search/", views.search_players_api, name="search_players_api"),
]
