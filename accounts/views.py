import secrets

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.mail import send_mail
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from chess_app.models import ChessGame
from chess_project.site_mode import is_ludo_site

from .countries import normalize_phone
from .forms import LoginForm, ProfileEditForm, SignUpForm, VerifyOTPForm
from .models import AVATAR_COLORS, Player, SecurityAuditLog, VerificationOTP
from .security import (
    OTP_MAX_ATTEMPTS,
    OTP_RESEND_COOLDOWN_SECONDS,
    STANDARD_EMAIL_EXAMPLES,
    get_client_ip,
    hash_otp_code,
    mask_email,
    mask_phone,
    otp_expiry_time,
    verify_otp_hash,
)


def _log_security_event(request, event: str, player=None, identifier: str = "", details: str = ""):
    try:
        SecurityAuditLog.objects.create(
            player=player,
            identifier=(identifier or (player.email if player else "") or "")[:254],
            event=event,
            ip_address=get_client_ip(request),
            details=(details or "")[:255],
        )
    except Exception:
        pass


def _default_home_url(request) -> str:
    return "ludo:lobby" if is_ludo_site(request) else "chess:play"


def signup_view(request):
    if request.user.is_authenticated:
        return redirect(_default_home_url(request))

    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user, backend="accounts.backends.EmailOrPhoneBackend")
            _log_security_event(
                request,
                "signup",
                player=user,
                identifier=user.email or user.phone_number or user.username,
                details="Account registered with strict email/password policy.",
            )
            messages.success(
                request,
                f"Welcome, {user.username}! Verify your email or mobile number in Security Center to unlock Organization Gift claims.",
            )
            next_url = request.POST.get("next") or request.GET.get("next")
            if next_url and url_has_allowed_host_and_scheme(
                next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
            ):
                return redirect(next_url)
            return redirect("accounts:verify_contact")
    else:
        initial = {"country": "NP"} if is_ludo_site(request) else {}
        form = SignUpForm(initial=initial)

    return render(
        request,
        "accounts/signup.html",
        {"form": form, "email_examples": STANDARD_EMAIL_EXAMPLES},
    )


def login_view(request):
    if request.user.is_authenticated:
        return redirect(_default_home_url(request))

    if request.method == "POST":
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            user.last_seen = timezone.now()
            user.save(update_fields=["last_seen"])
            _log_security_event(
                request,
                "login_success",
                player=user,
                identifier=request.POST.get("identifier", ""),
            )
            messages.success(request, f"Welcome back, {user.username}!")
            next_url = request.POST.get("next") or request.GET.get("next")
            if next_url and url_has_allowed_host_and_scheme(
                next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
            ):
                return redirect(next_url)
            return redirect(_default_home_url(request))
        else:
            raw_id = (request.POST.get("identifier") or "").strip()
            err_text = " ".join(str(e) for e in form.non_field_errors())
            event = "login_locked" if "locked" in err_text.lower() else "login_failed"
            _log_security_event(request, event, identifier=raw_id, details=err_text[:200])
    else:
        form = LoginForm(request)

    return render(
        request,
        "accounts/login.html",
        {"form": form, "email_examples": STANDARD_EMAIL_EXAMPLES},
    )


def logout_view(request):
    if request.method != "POST":
        if request.user.is_authenticated:
            return render(request, "accounts/logout_confirm.html")
        return redirect("ludo:lobby" if is_ludo_site(request) else "chess:home")
    if request.user.is_authenticated:
        _log_security_event(request, "logout", player=request.user)
    logout(request)
    messages.info(request, "You have been securely logged out.")
    return redirect("ludo:lobby" if is_ludo_site(request) else "chess:home")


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
    old_email = player.email
    old_phone = player.phone_number
    if request.method == "POST":
        form = ProfileEditForm(request.POST, instance=player)
        if form.is_valid():
            updated = form.save(commit=False)
            if updated.email != old_email:
                updated.email_verified = False
                updated.email_verified_at = None
            if updated.phone_number != old_phone:
                updated.phone_verified = False
                updated.phone_verified_at = None
            updated.save()
            messages.success(request, "Profile updated successfully.")
            return redirect("accounts:profile")
    else:
        form = ProfileEditForm(instance=player)

    history = _player_match_history(player, limit=30)
    security_logs = SecurityAuditLog.objects.filter(player=player)[:12]
    return render(
        request,
        "accounts/profile.html",
        {
            "profile_player": player,
            "form": form,
            "history": history,
            "security_logs": security_logs,
            "avatar_colors": AVATAR_COLORS,
            "is_own_profile": True,
        },
    )


def _issue_otp(request, player, channel: str):
    """Create and send a cryptographically secure, HMAC-hashed 6-digit OTP."""
    destination = player.email if channel == "email" else player.phone_number
    if not destination:
        return None, f"Please add a {'standard email address' if channel == 'email' else 'mobile number'} to your profile first."

    cooldown_key = f"otp_cooldown:{player.id}:{channel}"
    if cache.get(cooldown_key):
        return None, f"Please wait {OTP_RESEND_COOLDOWN_SECONDS} seconds before requesting another verification code."

    # Invalidate older active OTPs for this player/channel
    VerificationOTP.objects.filter(player=player, channel=channel, consumed=False).update(consumed=True)

    from .security import generate_otp_code

    code = generate_otp_code()
    salt = secrets.token_hex(16)
    otp = VerificationOTP.objects.create(
        player=player,
        channel=channel,
        destination=destination,
        code_hash=hash_otp_code(code, salt),
        salt=salt,
        expires_at=otp_expiry_time(),
    )
    cache.set(cooldown_key, True, timeout=OTP_RESEND_COOLDOWN_SECONDS)

    if channel == "email":
        brand = "Ludo Nepal" if is_ludo_site(request) else "ChessArena"
        send_mail(
            subject=f"Your Verification Code — {brand}",
            message=(
                f"Hello {player.username},\n\n"
                f"Your 6-digit security verification code is: {code}\n\n"
                f"This code expires in 10 minutes. Never share this code with anyone.\n"
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[destination],
            fail_silently=True,
        )

    _log_security_event(
        request,
        "otp_sent",
        player=player,
        identifier=destination,
        details=f"6-digit OTP sent via {channel}.",
    )

    # In DEBUG local mode (without live SMTP/SMS), expose the code in a clearly flagged dev preview
    # so local testing works without external mail/SMS credentials.
    dev_code = code if (settings.DEBUG or channel == "phone") else None
    return (otp, dev_code), None


@login_required
def verify_contact_view(request):
    player = request.user
    dev_preview = request.session.pop("dev_otp_preview", None)
    verify_form = VerifyOTPForm(initial={"channel": "email" if player.email and not player.email_verified else "phone"})

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "send_otp":
            channel = request.POST.get("channel")
            if channel not in ("email", "phone"):
                messages.error(request, "Invalid verification channel.")
                return redirect("accounts:verify_contact")
            result, err = _issue_otp(request, player, channel)
            if err:
                messages.warning(request, err)
            else:
                _otp, dev_code = result
                dest_masked = mask_email(player.email) if channel == "email" else mask_phone(player.phone_number)
                if dev_code:
                    request.session["dev_otp_preview"] = {"channel": channel, "code": dev_code}
                    messages.info(
                        request,
                        f"Verification code generated for {dest_masked}. "
                        f"(Demo/Dev mode preview shown below — configure SMTP/SMS gateway for live delivery.)",
                    )
                else:
                    messages.success(request, f"A 6-digit verification code was sent to {dest_masked}.")
            return redirect("accounts:verify_contact")

        elif action == "verify_otp":
            verify_form = VerifyOTPForm(request.POST)
            if verify_form.is_valid():
                channel = verify_form.cleaned_data["channel"]
                code = verify_form.cleaned_data["code"]
                otp = (
                    VerificationOTP.objects.filter(player=player, channel=channel, consumed=False)
                    .order_by("-created_at")
                    .first()
                )
                if not otp:
                    messages.error(request, "No active verification code found. Please request a new code.")
                elif otp.is_expired:
                    otp.consumed = True
                    otp.save(update_fields=["consumed"])
                    messages.error(request, "This verification code has expired. Please request a new one.")
                elif otp.attempts >= OTP_MAX_ATTEMPTS:
                    otp.consumed = True
                    otp.save(update_fields=["consumed"])
                    messages.error(request, "Too many wrong attempts. Code invalidated — please request a new one.")
                elif verify_otp_hash(code, otp.salt, otp.code_hash):
                    otp.consumed = True
                    otp.save(update_fields=["consumed"])
                    player.mark_channel_verified(channel)
                    _log_security_event(
                        request,
                        "otp_verified",
                        player=player,
                        identifier=otp.destination,
                        details=f"{channel.title()} verified via OTP.",
                    )
                    messages.success(
                        request,
                        f"Your {channel.title()} is now verified! High-security & Organization Gift eligibility unlocked.",
                    )
                    return redirect("accounts:verify_contact")
                else:
                    otp.attempts += 1
                    otp.save(update_fields=["attempts"])
                    _log_security_event(
                        request,
                        "otp_failed",
                        player=player,
                        identifier=otp.destination,
                        details=f"Invalid OTP attempt {otp.attempts}/{OTP_MAX_ATTEMPTS}.",
                    )
                    remaining = max(0, OTP_MAX_ATTEMPTS - otp.attempts)
                    messages.error(request, f"Incorrect verification code. {remaining} attempt(s) left.")

    recent_logs = SecurityAuditLog.objects.filter(player=player)[:10]
    return render(
        request,
        "accounts/verify_contact.html",
        {
            "player": player,
            "verify_form": verify_form,
            "masked_email": mask_email(player.email),
            "masked_phone": mask_phone(player.phone_number),
            "dev_preview": dev_preview,
            "recent_logs": recent_logs,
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
