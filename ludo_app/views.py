from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.countries import COUNTRIES, get_country_flag_url, get_country_name
from accounts.models import SecurityAuditLog
from accounts.security import get_client_ip

from .models import (
    LudoGame,
    LudoPointTransaction,
    LudoProfile,
    LudoSeat,
    OrganizationGiftClaim,
    get_or_create_ludo_profile,
)
from .scoring import (
    ORGANIZATION_GIFT_TARGET_POINTS,
    ORGANIZATION_GIFT_TITLE,
    scoring_summary_rows,
)


def _broadcast_room_state(game: LudoGame, message: str = ""):
    try:
        channel_layer = get_channel_layer()
        if channel_layer:
            async_to_sync(channel_layer.group_send)(
                f"ludo_game_{game.code}",
                {
                    "type": "game_update",
                    "game": game.serialize_for_client(),
                    "event": {"type": "seat_joined", "message": message} if message else None,
                    "settlement": None,
                },
            )
    except Exception:
        pass


def _country_cup_standings(limit: int = 8) -> list[dict]:
    """Aggregate Ludo score & wins by country for the Country Cup rankings."""
    rows = (
        LudoProfile.objects.values("player__country")
        .annotate(
            total_points=Sum("points"),
            total_wins=Sum("wins"),
            total_losses=Sum("losses"),
            player_count=Count("id"),
        )
        .filter(total_points__gt=0)
        .order_by("-total_points", "-total_wins")[:limit]
    )
    standings = []
    for r in rows:
        code = (r["player__country"] or "UN").upper()
        standings.append(
            {
                "code": code,
                "name": get_country_name(code),
                "flag_url": get_country_flag_url(code),
                "total_points": r["total_points"] or 0,
                "total_wins": r["total_wins"] or 0,
                "total_losses": r["total_losses"] or 0,
                "player_count": r["player_count"] or 0,
            }
        )
    return standings


def ludo_lobby_view(request):
    """Attractive Ludo Arena Hub — shows gift progress, #1 leader, scoring rules & matchmaking."""
    user_profile = None
    active_user_games = []
    if request.user.is_authenticated:
        user_profile = get_or_create_ludo_profile(request.user)
        active_user_games = (
            LudoGame.objects.filter(seats__player=request.user, status__in=["waiting", "active"])
            .distinct()
            .order_by("-created_at")[:5]
        )

    open_rooms = (
        LudoGame.objects.filter(status="waiting", is_private=False)
        .select_related("created_by")
        .prefetch_related("seats__player")
        .order_by("-created_at")[:12]
    )
    live_rooms = (
        LudoGame.objects.filter(status="active", is_private=False)
        .prefetch_related("seats__player")
        .order_by("-started_at")[:8]
    )
    top_players = (
        LudoProfile.objects.select_related("player")
        .order_by("-points", "-wins", "-highest_points_reached")[:10]
    )
    champion = top_players[0] if top_players else None

    return render(
        request,
        "ludo/lobby.html",
        {
            "user_profile": user_profile,
            "active_user_games": active_user_games,
            "open_rooms": open_rooms,
            "live_rooms": live_rooms,
            "top_players": top_players,
            "champion": champion,
            "country_cup": _country_cup_standings(6),
            "gift_target": ORGANIZATION_GIFT_TARGET_POINTS,
            "gift_title": ORGANIZATION_GIFT_TITLE,
            "scoring_rows": scoring_summary_rows(),
        },
    )


@login_required
@require_POST
def quick_match_view(request):
    """Pair the authenticated player into an open public room or create a new one."""
    mode = request.POST.get("mode", "2p")
    if mode not in ("2p", "4p"):
        mode = "2p"

    get_or_create_ludo_profile(request.user)

    with transaction.atomic():
        # Check if already waiting/active in same mode
        existing = (
            LudoGame.objects.filter(seats__player=request.user, status="waiting", mode=mode, is_private=False)
            .first()
        )
        if existing:
            return redirect("ludo:room", code=existing.code)

        candidates = (
            LudoGame.objects.select_for_update()
            .filter(status="waiting", is_private=False, mode=mode)
            .exclude(seats__player=request.user)
            .order_by("created_at")
        )
        joined_game = None
        for cand in candidates:
            used_colors = list(cand.seats.values_list("color", flat=True))
            if len(used_colors) < cand.max_players:
                next_color = next(c for c in cand.seat_palette if c not in used_colors)
                LudoSeat.objects.create(
                    game=cand,
                    player=request.user,
                    color=next_color,
                    seat_order=len(used_colors),
                )
                joined_game = cand
                break

        if joined_game is None:
            joined_game = LudoGame.objects.create(
                mode=mode,
                is_private=False,
                created_by=request.user,
            )
            LudoSeat.objects.create(
                game=joined_game,
                player=request.user,
                color=joined_game.seat_palette[0],
                seat_order=0,
            )
            messages.info(request, f"Created public {mode.upper()} room #{joined_game.code}. Waiting for players!")
        else:
            started = joined_game.start_if_full()
            msg = (
                f"{request.user.username} joined! Match is LIVE!"
                if started
                else f"{request.user.username} joined room #{joined_game.code}."
            )
            messages.success(request, msg)
            _broadcast_room_state(joined_game, msg)

    return redirect("ludo:room", code=joined_game.code)


@login_required
@require_POST
def create_private_room_view(request):
    mode = request.POST.get("mode", "2p")
    if mode not in ("2p", "4p"):
        mode = "2p"

    get_or_create_ludo_profile(request.user)
    with transaction.atomic():
        game = LudoGame.objects.create(
            mode=mode,
            is_private=True,
            created_by=request.user,
        )
        LudoSeat.objects.create(
            game=game,
            player=request.user,
            color=game.seat_palette[0],
            seat_order=0,
        )
    messages.success(request, f"Private room #{game.code} created! Share the code with your friends.")
    return redirect("ludo:room", code=game.code)


@login_required
@require_POST
def join_room_view(request):
    code = (request.POST.get("code") or "").strip().upper()
    if not code:
        messages.error(request, "Enter a valid 6-character room code.")
        return redirect("ludo:lobby")

    game = LudoGame.objects.filter(code=code).first()
    if not game:
        messages.error(request, f"No Ludo room found with code '{code}'.")
        return redirect("ludo:lobby")

    get_or_create_ludo_profile(request.user)
    if game.seats.filter(player=request.user).exists():
        return redirect("ludo:room", code=game.code)

    if game.status != "waiting":
        return redirect("ludo:room", code=game.code)

    with transaction.atomic():
        locked = LudoGame.objects.select_for_update().get(pk=game.pk)
        if locked.status != "waiting":
            return redirect("ludo:room", code=locked.code)
        used_colors = list(locked.seats.values_list("color", flat=True))
        if len(used_colors) >= locked.max_players:
            messages.warning(request, f"Room #{locked.code} is already full.")
            return redirect("ludo:lobby")
        next_color = next(c for c in locked.seat_palette if c not in used_colors)
        LudoSeat.objects.create(
            game=locked,
            player=request.user,
            color=next_color,
            seat_order=len(used_colors),
        )
        started = locked.start_if_full()
        msg = (
            f"{request.user.username} joined! Match started!"
            if started
            else f"{request.user.username} joined room #{locked.code}."
        )
        _broadcast_room_state(locked, msg)
        messages.success(request, msg)

    return redirect("ludo:room", code=game.code)


@login_required
def ludo_room_view(request, code: str):
    game = get_object_or_404(LudoGame, code=code.upper())
    user_profile = get_or_create_ludo_profile(request.user)
    seat = game.seat_for_user(request.user)
    can_join = game.status == "waiting" and seat is None and game.seats.count() < game.max_players

    return render(
        request,
        "ludo/room.html",
        {
            "game": game,
            "game_json": game.serialize_for_client(),
            "seat": seat,
            "can_join": can_join,
            "user_profile": user_profile,
            "gift_target": ORGANIZATION_GIFT_TARGET_POINTS,
            "scoring_rows": scoring_summary_rows(),
        },
    )


def ludo_bot_view(request):
    """Offline Practice vs Computer AI — fun, instant, no organization points awarded."""
    featured_codes = ["NP", "IN", "US", "GB", "JP", "NO", "DE", "FR", "BR", "AU", "CA", "PK", "BD", "KR"]
    country_options = [
        {"code": code, "name": name, "flag_url": get_country_flag_url(code)}
        for code, name, _ in COUNTRIES
    ]
    default_country = request.user.country if request.user.is_authenticated else "NP"
    return render(
        request,
        "ludo/bot.html",
        {
            "gift_target": ORGANIZATION_GIFT_TARGET_POINTS,
            "country_options": country_options,
            "featured_codes": featured_codes,
            "default_country": default_country,
        },
    )


def ludo_leaderboard_view(request):
    q = (request.GET.get("q") or "").strip()
    country = (request.GET.get("country") or "").strip().upper()
    profiles = LudoProfile.objects.select_related("player").all()
    if q:
        profiles = profiles.filter(
            Q(player__username__icontains=q) | Q(player__country__iexact=q.upper())
        )
    if country and len(country) == 2:
        profiles = profiles.filter(player__country=country)
    profiles = list(profiles.order_by("-points", "-wins", "-highest_points_reached")[:50])
    champion = profiles[0] if profiles else None

    recent_claims = (
        OrganizationGiftClaim.objects.select_related("player")
        .filter(status__in=["approved", "delivered"])
        .order_by("-created_at")[:10]
    )

    return render(
        request,
        "ludo/leaderboard.html",
        {
            "profiles": profiles,
            "champion": champion,
            "country_cup": _country_cup_standings(12),
            "recent_claims": recent_claims,
            "gift_target": ORGANIZATION_GIFT_TARGET_POINTS,
            "gift_title": ORGANIZATION_GIFT_TITLE,
            "scoring_rows": scoring_summary_rows(),
            "query": q,
            "selected_country": country,
        },
    )


@login_required
def ludo_rewards_view(request):
    """Claim the 1,000-Point Organization Gift & review immutable point ledger."""
    profile = get_or_create_ludo_profile(request.user)
    player = request.user

    if request.method == "POST":
        if not player.is_contact_verified:
            messages.error(
                request,
                "High-security rule: Please verify your Email or Mobile Number with a 6-digit OTP before claiming the Organization Gift.",
            )
            return redirect("accounts:verify_contact")

        delivery_note = (request.POST.get("delivery_note") or "").strip()[:255]
        with transaction.atomic():
            locked_profile = LudoProfile.objects.select_for_update().get(pk=profile.pk)
            if locked_profile.points < ORGANIZATION_GIFT_TARGET_POINTS:
                needed = ORGANIZATION_GIFT_TARGET_POINTS - locked_profile.points
                messages.warning(
                    request,
                    f"You need {needed} more point(s) to reach the {ORGANIZATION_GIFT_TARGET_POINTS}-point Organization Gift goal.",
                )
                return redirect("ludo:rewards")

            locked_profile.apply_point_delta(
                -ORGANIZATION_GIFT_TARGET_POINTS,
                reason=f"Redeemed {ORGANIZATION_GIFT_TITLE}",
                tx_type="gift_redeem",
            )
            locked_profile.total_gifts_claimed += 1
            locked_profile.save(update_fields=["total_gifts_claimed", "updated_at"])

            claim = OrganizationGiftClaim.objects.create(
                player=player,
                points_spent=ORGANIZATION_GIFT_TARGET_POINTS,
                contact_email=player.email or "",
                contact_phone=player.phone_number or "",
                delivery_note=delivery_note,
                status="pending",
            )
            SecurityAuditLog.objects.create(
                player=player,
                identifier=player.email or player.phone_number or player.username,
                event="gift_claim",
                ip_address=get_client_ip(request),
                details=f"Claim #{claim.id} submitted for {ORGANIZATION_GIFT_TARGET_POINTS} pts.",
            )

        messages.success(
            request,
            f"🎁 Congratulations {player.username}! Your Organization Gift claim (#{claim.id}) for {ORGANIZATION_GIFT_TARGET_POINTS} points has been submitted for verification.",
        )
        return redirect("ludo:rewards")

    transactions = LudoPointTransaction.objects.filter(player=player).select_related("game")[:40]
    claims = OrganizationGiftClaim.objects.filter(player=player)[:15]
    return render(
        request,
        "ludo/rewards.html",
        {
            "profile": profile,
            "transactions": transactions,
            "claims": claims,
            "gift_target": ORGANIZATION_GIFT_TARGET_POINTS,
            "gift_title": ORGANIZATION_GIFT_TITLE,
            "scoring_rows": scoring_summary_rows(),
        },
    )


def ludo_rules_view(request):
    return render(
        request,
        "ludo/rules.html",
        {
            "gift_target": ORGANIZATION_GIFT_TARGET_POINTS,
            "gift_title": ORGANIZATION_GIFT_TITLE,
            "scoring_rows": scoring_summary_rows(),
        },
    )
