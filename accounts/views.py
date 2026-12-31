from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from chess_app.models import ChessGame

from .countries import normalize_phone
from .forms import LoginForm, ProfileEditForm, SignUpForm
from .models import AVATAR_COLORS, Player


def signup_view(request):
    if request.user.is_authenticated:
        return redirect("chess:play")

    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user, backend="accounts.backends.EmailOrPhoneBackend")
            messages.success(request, f"Welcome to ChessArena, {user.username}! Ready to play.")
            next_url = request.POST.get("next") or request.GET.get("next")
            if next_url and url_has_allowed_host_and_scheme(
                next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
            ):
                return redirect(next_url)
            return redirect("chess:play")
    else:
        form = SignUpForm()

    return render(request, "accounts/signup.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("chess:play")

    if request.method == "POST":
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            user.last_seen = timezone.now()
            user.save(update_fields=["last_seen"])
            messages.success(request, f"Welcome back, {user.username}!")
            next_url = request.POST.get("next") or request.GET.get("next")
            if next_url and url_has_allowed_host_and_scheme(
                next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
            ):
                return redirect(next_url)
            return redirect("chess:play")
    else:
        form = LoginForm(request)

    return render(request, "accounts/login.html", {"form": form})


def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect("chess:home")


def _player_match_history(player, limit=30):
    games = (
        ChessGame.objects.filter(Q(white_player=player) | Q(black_player=player))
        .exclude(status="waiting")
        .select_related("white_player", "black_player", "winner")
        .order_by("-created_at")[:limit]
    )
    history = []
    for g in games:
        is_white = g.white_player_id == player.id
        opponent = g.black_player if is_white else g.white_player
        rating_change = g.white_rating_change if is_white else g.black_rating_change
        if g.status == "active":
            outcome = "LIVE"
        elif g.winner_id is None:
            outcome = "DRAW"
        elif g.winner_id == player.id:
            outcome = "WIN"
        else:
            outcome = "LOSS"
        history.append(
            {
                "game": g,
                "opponent": opponent,
                "played_as": "White" if is_white else "Black",
                "outcome": outcome,
                "rating_change": rating_change,
            }
        )
    return history


@login_required
def profile_view(request):
    player = request.user
    if request.method == "POST":
        form = ProfileEditForm(request.POST, instance=player)
        if form.is_valid():
            form.save()
            messages.success(request, "Profile updated successfully.")
            return redirect("accounts:profile")
    else:
        form = ProfileEditForm(instance=player)

    history = _player_match_history(player, limit=30)
    return render(
        request,
        "accounts/profile.html",
        {
            "profile_player": player,
            "form": form,
            "history": history,
            "avatar_colors": AVATAR_COLORS,
            "is_own_profile": True,
        },
    )


def player_detail_view(request, username):
    player = get_object_or_404(Player, username__iexact=username)
    history = _player_match_history(player, limit=30)
    return render(
        request,
        "accounts/player_detail.html",
        {
            "profile_player": player,
            "history": history,
            "is_own_profile": request.user.is_authenticated and request.user.id == player.id,
        },
    )


@login_required
def search_players_api(request):
    q = (request.GET.get("q") or "").strip()
    if len(q) < 1:
        return JsonResponse({"players": []})

    phone_q = normalize_phone(q)
    filt = (
        Q(username__icontains=q)
        | Q(email__iexact=q.lower())
        | Q(country__iexact=q.upper())
    )
    if phone_q and len(phone_q.lstrip("+")) >= 6:
        filt |= Q(phone_number=phone_q) | Q(phone_number=phone_q.lstrip("+"))

    qs = Player.objects.filter(filt)
    if request.user.is_authenticated:
        qs = qs.exclude(id=request.user.id)
    players = [p.to_public_dict() for p in qs[:12]]
    return JsonResponse({"players": players})
