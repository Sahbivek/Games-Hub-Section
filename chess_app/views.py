import json
import random

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.countries import COUNTRIES, get_country_name, normalize_phone
from accounts.models import Player

from .engine import build_pgn
from .models import ChessGame, MatchmakingTicket, Puzzle

TIME_CONTROLS = [
    {"label": "1 min", "sub": "Bullet", "seconds": 60, "increment": 0, "icon": "bolt"},
    {"label": "1+1", "sub": "Bullet", "seconds": 60, "increment": 1, "icon": "bolt"},
    {"label": "3 min", "sub": "Blitz", "seconds": 180, "increment": 0, "icon": "flame"},
    {"label": "3+2", "sub": "Blitz", "seconds": 180, "increment": 2, "icon": "flame"},
    {"label": "5 min", "sub": "Blitz", "seconds": 300, "increment": 0, "icon": "flame"},
    {"label": "5+3", "sub": "Blitz", "seconds": 300, "increment": 3, "icon": "flame"},
    {"label": "10 min", "sub": "Rapid", "seconds": 600, "increment": 0, "icon": "clock"},
    {"label": "15+10", "sub": "Rapid", "seconds": 900, "increment": 10, "icon": "clock"},
    {"label": "Unlimited", "sub": "Casual", "seconds": 0, "increment": 0, "icon": "infinity"},
]


def _parse_time_control(raw_tc, raw_inc):
    """Safely parse and clamp time control (seconds) and increment (seconds)."""
    try:
        tc = int(raw_tc)
    except (TypeError, ValueError):
        tc = 300
    try:
        inc = int(raw_inc)
    except (TypeError, ValueError):
        inc = 3
    tc = max(0, min(7200, tc))
    inc = max(0, min(180, inc))
    return tc, inc


def _notify_game_joined(code: str):
    channel_layer = get_channel_layer()
    if channel_layer:
        async_to_sync(channel_layer.group_send)(
            f"game_{code}",
            {"type": "player_joined_event"},
        )


def home_view(request):
    top_players = Player.objects.all()[:6]
    live_games = (
        ChessGame.objects.filter(status="active", is_private=False)
        .select_related("white_player", "black_player")
        .order_by("-started_at")[:6]
    )
    total_players = Player.objects.count()
    total_games = ChessGame.objects.filter(status="finished").count()
    return render(
        request,
        "chess/home.html",
        {
            "top_players": top_players,
            "live_games": live_games,
            "total_players": total_players,
            "total_games": total_games,
            "time_controls": TIME_CONTROLS,
        },
    )


def play_lobby_view(request):
    waiting_games = (
        ChessGame.objects.filter(status="waiting", is_private=False)
        .select_related("creator", "white_player", "black_player")
        .order_by("-created_at")[:12]
    )
    my_active_games = []
    my_invitations = []
    if request.user.is_authenticated:
        my_active_games = (
            ChessGame.objects.filter(
                Q(white_player=request.user) | Q(black_player=request.user),
                status__in=["active", "waiting"],
            )
            .select_related("white_player", "black_player", "creator")
            .order_by("-created_at")[:8]
        )
        my_invitations = (
            ChessGame.objects.filter(invited_player=request.user, status="waiting")
            .select_related("creator", "white_player", "black_player")
            .order_by("-created_at")[:6]
        )

    other_players = []
    if request.user.is_authenticated:
        other_players = Player.objects.exclude(id=request.user.id).order_by("-last_seen", "-rating")[:10]
    else:
        other_players = Player.objects.order_by("-rating")[:8]

    return render(
        request,
        "chess/play.html",
        {
            "time_controls": TIME_CONTROLS,
            "waiting_games": waiting_games,
            "my_active_games": my_active_games,
            "my_invitations": my_invitations,
            "other_players": other_players,
        },
    )


@login_required
def create_game_view(request):
    if request.method != "POST":
        return redirect("chess:play")

    tc, inc = _parse_time_control(request.POST.get("time_control", 300), request.POST.get("increment", 3))
    color_pref = request.POST.get("color", "random")
    is_private = request.POST.get("is_private") == "1"

    if color_pref == "white":
        w, b = request.user, None
    elif color_pref == "black":
        w, b = None, request.user
    else:
        if random.choice([True, False]):
            w, b = request.user, None
        else:
            w, b = None, request.user

    game = ChessGame.objects.create(
        creator=request.user,
        white_player=w,
        black_player=b,
        status="waiting",
        time_control_seconds=max(0, tc),
        increment_seconds=max(0, inc),
        white_time_left=float(max(0, tc)),
        black_time_left=float(max(0, tc)),
        white_rating_before=w.rating if w else 1200,
        black_rating_before=b.rating if b else 1200,
        is_private=is_private,
    )
    return redirect("chess:game_room", code=game.code)


@login_required
def challenge_player_view(request):
    """Challenge a specific friend by email, mobile number, or username."""
    if request.method != "POST":
        return redirect("chess:play")

    identifier = (request.POST.get("identifier") or "").strip()
    tc, inc = _parse_time_control(request.POST.get("time_control", 300), request.POST.get("increment", 3))

    if not identifier:
        messages.error(request, "Enter your friend's email, mobile number, or username.")
        return redirect("chess:play")

    phone_q = normalize_phone(identifier)
    query = Q(username__iexact=identifier) | Q(email__iexact=identifier.lower())
    if phone_q and len(phone_q.lstrip("+")) >= 6:
        query |= Q(phone_number=phone_q) | Q(phone_number=phone_q.lstrip("+"))

    opponent = Player.objects.filter(query).first()
    if not opponent:
        messages.error(request, f"No player found matching '{identifier}'. Share a private room link instead!")
        return redirect("chess:play")
    if opponent.id == request.user.id:
        messages.warning(request, "You cannot challenge yourself — try Play vs Computer!")
        return redirect("chess:play")

    if random.choice([True, False]):
        w, b = request.user, None
    else:
        w, b = None, request.user

    game = ChessGame.objects.create(
        creator=request.user,
        white_player=w,
        black_player=b,
        invited_player=opponent,
        status="waiting",
        time_control_seconds=max(0, tc),
        increment_seconds=max(0, inc),
        white_time_left=float(max(0, tc)),
        black_time_left=float(max(0, tc)),
        white_rating_before=w.rating if w else 1200,
        black_rating_before=b.rating if b else 1200,
        is_private=True,
    )

    # Real-time challenge notification via lobby WS if opponent is online
    channel_layer = get_channel_layer()
    if channel_layer:
        async_to_sync(channel_layer.group_send)(
            f"user_{opponent.id}",
            {
                "type": "challenge_event",
                "from_username": request.user.username,
                "from_country": request.user.country,
                "time_label": game.time_control_label,
                "code": game.code,
                "url": f"/game/{game.code}/",
            },
        )

    messages.success(request, f"Challenge sent to {opponent.username}! Waiting for them to join.")
    return redirect("chess:game_room", code=game.code)


@login_required
def join_by_code_view(request):
    code = (request.POST.get("code") or request.GET.get("code") or "").strip().upper()
    if not code:
        messages.error(request, "Please enter a valid 6-character room code.")
        return redirect("chess:play")
    game = ChessGame.objects.filter(code=code).first()
    if not game:
        messages.error(request, f"Game room '{code}' was not found.")
        return redirect("chess:play")
    return redirect("chess:game_room", code=game.code)


def game_room_view(request, code):
    norm_code = code.upper()
    joined_now = False

    if request.user.is_authenticated:
        with transaction.atomic():
            game = get_object_or_404(
                ChessGame.objects.select_for_update(),
                code=norm_code,
            )
            if (
                game.status == "waiting"
                and request.user.id not in (game.white_player_id, game.black_player_id)
                and (game.invited_player_id is None or game.invited_player_id == request.user.id)
            ):
                if game.white_player_id is None:
                    game.white_player = request.user
                    game.white_rating_before = request.user.rating
                    joined_now = True
                elif game.black_player_id is None:
                    game.black_player = request.user
                    game.black_rating_before = request.user.rating
                    joined_now = True

                if joined_now and game.white_player_id and game.black_player_id:
                    game.status = "active"
                    game.started_at = timezone.now()
                    game.turn_started_at = timezone.now()
                    game.save()

    if joined_now:
        _notify_game_joined(norm_code)

    game = get_object_or_404(
        ChessGame.objects.select_related("white_player", "black_player", "creator", "winner"),
        code=norm_code,
    )

    viewer_color = None
    is_spectator = True
    if request.user.is_authenticated:
        if game.white_player_id == request.user.id:
            viewer_color = "w"
            is_spectator = False
        elif game.black_player_id == request.user.id:
            viewer_color = "b"
            is_spectator = False

    invite_url = request.build_absolute_uri(f"/game/{game.code}/")

    return render(
        request,
        "chess/game.html",
        {
            "game": game,
            "viewer_color": viewer_color,
            "is_spectator": is_spectator,
            "invite_url": invite_url,
            "current_user_id": request.user.id if request.user.is_authenticated else None,
        },
    )


def game_pgn_download(request, code):
    game = get_object_or_404(ChessGame, code=code.upper())
    pgn = build_pgn(game)
    resp = HttpResponse(pgn, content_type="application/x-chess-pgn")
    resp["Content-Disposition"] = f'attachment; filename="chessarena-{game.code}.pgn"'
    return resp


def train_view(request):
    return render(request, "chess/train.html")


def puzzles_view(request):
    puzzles = list(Puzzle.objects.all().values("id", "title", "fen", "solution_uci", "rating", "theme", "hint", "difficulty"))
    return render(request, "chess/puzzles.html", {"puzzles_json": json.dumps(puzzles), "puzzle_count": len(puzzles)})


def learn_view(request):
    return render(request, "chess/learn.html")


def watch_view(request):
    live_games = (
        ChessGame.objects.filter(status="active")
        .select_related("white_player", "black_player")
        .order_by("-started_at")[:24]
    )
    recent_finished = (
        ChessGame.objects.filter(status="finished")
        .select_related("white_player", "black_player", "winner")
        .order_by("-finished_at")[:18]
    )
    return render(
        request,
        "chess/watch.html",
        {"live_games": live_games, "recent_finished": recent_finished},
    )


def community_view(request):
    country_filter = (request.GET.get("country") or "").upper().strip()
    search_q = (request.GET.get("q") or "").strip()

    players = Player.objects.all()
    if country_filter:
        players = players.filter(country=country_filter)
    if search_q:
        phone_q = normalize_phone(search_q)
        filt = Q(username__icontains=search_q) | Q(email__iexact=search_q.lower())
        if phone_q and len(phone_q.lstrip("+")) >= 6:
            filt |= Q(phone_number=phone_q) | Q(phone_number=phone_q.lstrip("+"))
        players = players.filter(filt)

    players = list(players.order_by("-rating", "-wins", "username")[:100])

    # Country breakdown stats
    country_codes_present = sorted(set(Player.objects.values_list("country", flat=True)))
    country_options = [(c, get_country_name(c)) for c in country_codes_present if c]

    return render(
        request,
        "chess/community.html",
        {
            "players": players,
            "country_filter": country_filter,
            "search_q": search_q,
            "country_options": country_options,
            "all_countries": COUNTRIES,
            "time_controls": TIME_CONTROLS,
        },
    )


def help_view(request):
    return render(request, "chess/help.html")
