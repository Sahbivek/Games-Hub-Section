import secrets
import string
from datetime import timedelta

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone

from .engine import (
    COLORS,
    TURN_TIMEOUT_SECONDS,
    TWO_PLAYER_COLORS,
    create_initial_state,
)
from .scoring import ORGANIZATION_GIFT_TARGET_POINTS, rank_tier_for_points, score_delta_for_placement


def generate_room_code(length: int = 6) -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(alphabet) for _ in range(length))


class LudoProfile(models.Model):
    """Per-player Ludo statistics and Organization Gift points wallet."""

    player = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ludo_profile",
    )
    points = models.PositiveIntegerField(default=0, db_index=True)
    highest_points_reached = models.PositiveIntegerField(default=0)
    wins = models.PositiveIntegerField(default=0)
    losses = models.PositiveIntegerField(default=0)
    games_played = models.PositiveIntegerField(default=0)
    total_captures = models.PositiveIntegerField(default=0)
    current_streak = models.IntegerField(default=0)
    best_streak = models.PositiveIntegerField(default=0)
    total_gifts_claimed = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-points", "-wins", "-highest_points_reached", "player__username"]

    @property
    def win_rate(self) -> float:
        if self.games_played == 0:
            return 0.0
        return round((self.wins / self.games_played) * 100, 1)

    @property
    def gift_progress_pct(self) -> int:
        pct = int(round((self.points / ORGANIZATION_GIFT_TARGET_POINTS) * 100))
        return max(0, min(100, pct))

    @property
    def points_to_gift(self) -> int:
        return max(0, ORGANIZATION_GIFT_TARGET_POINTS - self.points)

    @property
    def is_gift_eligible(self) -> bool:
        return self.points >= ORGANIZATION_GIFT_TARGET_POINTS

    @property
    def rank_tier(self) -> dict:
        return rank_tier_for_points(self.points)

    def apply_point_delta(self, delta: int, reason: str, game=None, tx_type: str = "match"):
        """Atomically adjust points (floor 0) and record an immutable audit ledger row."""
        old_balance = self.points
        new_balance = max(0, old_balance + int(delta))
        actual_delta = new_balance - old_balance
        self.points = new_balance
        if new_balance > self.highest_points_reached:
            self.highest_points_reached = new_balance
        self.save(update_fields=["points", "highest_points_reached", "updated_at"])
        return LudoPointTransaction.objects.create(
            player=self.player,
            game=game,
            tx_type=tx_type,
            delta=actual_delta,
            balance_after=new_balance,
            reason=reason[:200],
        )

    def __str__(self):
        return f"LudoProfile({self.player.username}: {self.points} pts, {self.wins}W/{self.losses}L)"


def get_or_create_ludo_profile(player) -> LudoProfile:
    profile, _ = LudoProfile.objects.get_or_create(player=player)
    return profile


class LudoGame(models.Model):
    """Server-authoritative online multiplayer Ludo match."""

    MODE_CHOICES = [
        ("2p", "2 Players"),
        ("4p", "4 Players"),
    ]
    STATUS_CHOICES = [
        ("waiting", "Waiting for Players"),
        ("active", "In Progress"),
        ("finished", "Finished"),
        ("cancelled", "Cancelled"),
    ]

    code = models.CharField(max_length=12, unique=True, db_index=True, default=generate_room_code)
    mode = models.CharField(max_length=4, choices=MODE_CHOICES, default="2p")
    max_players = models.PositiveSmallIntegerField(default=2)
    is_private = models.BooleanField(default=False)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="waiting", db_index=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ludo_games_created",
    )
    winner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ludo_games_won",
    )
    board_state = models.JSONField(default=dict, blank=True)
    turn_deadline = models.DateTimeField(null=True, blank=True)
    points_settled = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.code:
            for _ in range(10):
                cand = generate_room_code()
                if not LudoGame.objects.filter(code=cand).exists():
                    self.code = cand
                    break
        self.max_players = 2 if self.mode == "2p" else 4
        super().save(*args, **kwargs)

    @property
    def seat_palette(self) -> list[str]:
        return TWO_PLAYER_COLORS if self.mode == "2p" else COLORS

    def seat_for_user(self, user):
        if not user or not user.is_authenticated:
            return None
        return self.seats.filter(player=user).first()

    def start_if_full(self) -> bool:
        """Start match atomically once all seats are filled."""
        with transaction.atomic():
            game = LudoGame.objects.select_for_update().get(pk=self.pk)
            if game.status != "waiting":
                return False
            seats = list(game.seats.order_by("seat_order"))
            if len(seats) < game.max_players:
                return False
            colors = [s.color for s in seats]
            game.board_state = create_initial_state(colors)
            game.status = "active"
            game.started_at = timezone.now()
            game.turn_deadline = timezone.now() + timedelta(seconds=TURN_TIMEOUT_SECONDS)
            game.save(update_fields=["board_state", "status", "started_at", "turn_deadline"])
            self.board_state = game.board_state
            self.status = game.status
            self.started_at = game.started_at
            self.turn_deadline = game.turn_deadline
            return True

    def settle_match_points(self) -> list[dict]:
        """Settle Win/Loss points exactly once inside an atomic DB transaction."""
        with transaction.atomic():
            game = LudoGame.objects.select_for_update().get(pk=self.pk)
            if game.points_settled or game.status != "finished":
                return []
            finish_order = game.board_state.get("finish_order", [])
            captures_map = game.board_state.get("captures", {})
            forfeited_set = set(game.board_state.get("forfeited", []))
            seats = list(game.seats.select_related("player").order_by("seat_order"))
            total_players = len(seats)
            results = []

            for seat in seats:
                try:
                    placement = finish_order.index(seat.color) + 1
                except ValueError:
                    placement = total_players
                is_forfeit = seat.forfeited or (seat.color in forfeited_set)
                delta = score_delta_for_placement(total_players, placement, forfeited=is_forfeit)

                profile = LudoProfile.objects.select_for_update().get_or_create(player=seat.player)[0]
                profile.games_played += 1
                profile.total_captures += int(captures_map.get(seat.color, 0))
                if placement == 1:
                    profile.wins += 1
                    profile.current_streak = profile.current_streak + 1 if profile.current_streak >= 0 else 1
                    if profile.current_streak > profile.best_streak:
                        profile.best_streak = profile.current_streak
                    game.winner = seat.player
                else:
                    profile.losses += 1
                    profile.current_streak = profile.current_streak - 1 if profile.current_streak <= 0 else -1
                profile.save(
                    update_fields=[
                        "games_played",
                        "total_captures",
                        "wins",
                        "losses",
                        "current_streak",
                        "best_streak",
                        "updated_at",
                    ]
                )

                reason = (
                    f"Forfeit penalty in Ludo room #{game.code}"
                    if is_forfeit
                    else f"#{placement} place in {total_players}P Ludo room #{game.code}"
                )
                tx = profile.apply_point_delta(
                    delta,
                    reason=reason,
                    game=game,
                    tx_type="forfeit" if is_forfeit else ("win" if placement == 1 else "loss"),
                )
                seat.placement = placement
                seat.points_delta = tx.delta
                seat.save(update_fields=["placement", "points_delta"])

                results.append(
                    {
                        "player_id": seat.player_id,
                        "username": seat.player.username,
                        "color": seat.color,
                        "placement": placement,
                        "points_delta": tx.delta,
                        "new_points": profile.points,
                        "forfeited": is_forfeit,
                    }
                )

            game.points_settled = True
            game.finished_at = timezone.now()
            game.turn_deadline = None
            game.save(update_fields=["winner", "points_settled", "finished_at", "turn_deadline"])
            self.winner = game.winner
            self.points_settled = True
            return sorted(results, key=lambda r: r["placement"])

    def serialize_for_client(self) -> dict:
        seats = list(self.seats.select_related("player", "player__ludo_profile").order_by("seat_order"))
        seat_dicts = []
        for s in seats:
            lp = getattr(s.player, "ludo_profile", None)
            seat_dicts.append(
                {
                    "player_id": s.player_id,
                    "username": s.player.username,
                    "initials": s.player.initials,
                    "avatar_color": s.player.avatar_color,
                    "country": s.player.country,
                    "country_flag_url": s.player.country_flag_url,
                    "color": s.color,
                    "seat_order": s.seat_order,
                    "points": lp.points if lp else 0,
                    "verified": s.player.is_contact_verified,
                    "placement": s.placement,
                    "points_delta": s.points_delta,
                    "forfeited": s.forfeited,
                }
            )
        return {
            "code": self.code,
            "mode": self.mode,
            "max_players": self.max_players,
            "status": self.status,
            "is_private": self.is_private,
            "board_state": self.board_state,
            "seats": seat_dicts,
            "turn_deadline": self.turn_deadline.isoformat() if self.turn_deadline else None,
            "winner_id": self.winner_id,
            "points_settled": self.points_settled,
        }

    def __str__(self):
        return f"LudoGame({self.code}, {self.mode}, {self.status})"


class LudoSeat(models.Model):
    COLOR_CHOICES = [(c, c.title()) for c in COLORS]

    game = models.ForeignKey(LudoGame, on_delete=models.CASCADE, related_name="seats")
    player = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ludo_seats")
    color = models.CharField(max_length=10, choices=COLOR_CHOICES)
    seat_order = models.PositiveSmallIntegerField(default=0)
    placement = models.PositiveSmallIntegerField(null=True, blank=True)
    points_delta = models.IntegerField(default=0)
    forfeited = models.BooleanField(default=False)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["seat_order"]
        unique_together = [
            ("game", "player"),
            ("game", "color"),
        ]

    def __str__(self):
        return f"{self.player.username} as {self.color} in {self.game.code}"


class LudoPointTransaction(models.Model):
    """Immutable audit ledger for every point won, lost, penalized, or redeemed."""

    TX_TYPES = [
        ("win", "Match Win"),
        ("loss", "Match Loss / Placement"),
        ("forfeit", "Forfeit Penalty"),
        ("gift_redeem", "Organization Gift Claimed"),
        ("admin_adjust", "Organization Adjustment"),
    ]

    player = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ludo_point_transactions",
    )
    game = models.ForeignKey(
        LudoGame,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="point_transactions",
    )
    tx_type = models.CharField(max_length=20, choices=TX_TYPES, default="win")
    delta = models.IntegerField()
    balance_after = models.PositiveIntegerField()
    reason = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        sign = "+" if self.delta >= 0 else ""
        return f"{self.player.username}: {sign}{self.delta} pts ({self.reason})"


class OrganizationGiftClaim(models.Model):
    """Tracks players claiming the 1,000-Point Organization Gift Reward."""

    STATUS_CHOICES = [
        ("pending", "Pending Verification"),
        ("approved", "Approved by Organization"),
        ("delivered", "Gift Delivered"),
        ("rejected", "Rejected"),
    ]

    player = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="gift_claims",
    )
    points_spent = models.PositiveIntegerField(default=ORGANIZATION_GIFT_TARGET_POINTS)
    contact_email = models.EmailField(blank=True, default="")
    contact_phone = models.CharField(max_length=25, blank=True, default="")
    delivery_note = models.CharField(max_length=255, blank=True, default="")
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="pending", db_index=True)
    admin_note = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"GiftClaim({self.player.username}, {self.points_spent} pts, {self.status})"
