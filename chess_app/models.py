import secrets
import string

from django.conf import settings
from django.db import models
from django.utils import timezone


def generate_game_code(length: int = 6) -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(alphabet) for _ in range(length))


class ChessGame(models.Model):
    STATUS_CHOICES = [
        ("waiting", "Waiting for Opponent"),
        ("active", "Active"),
        ("finished", "Finished"),
        ("aborted", "Aborted"),
    ]

    RESULT_CHOICES = [
        ("*", "In Progress"),
        ("1-0", "White Won"),
        ("0-1", "Black Won"),
        ("1/2-1/2", "Draw"),
    ]

    REASON_CHOICES = [
        ("", ""),
        ("checkmate", "Checkmate"),
        ("timeout", "Time Out"),
        ("resignation", "Resignation"),
        ("draw_agreement", "Draw by Agreement"),
        ("stalemate", "Stalemate"),
        ("insufficient_material", "Insufficient Material"),
        ("threefold_repetition", "Threefold Repetition"),
        ("fifty_move_rule", "50-Move Rule"),
        ("aborted", "Aborted"),
    ]

    code = models.CharField(max_length=12, unique=True, db_index=True, default=generate_game_code)
    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="created_games",
    )
    white_player = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="games_as_white",
    )
    black_player = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="games_as_black",
    )
    invited_player = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invited_games",
    )
    winner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="won_games",
    )

    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="waiting", db_index=True)
    result = models.CharField(max_length=10, choices=RESULT_CHOICES, default="*")
    result_reason = models.CharField(max_length=30, choices=REASON_CHOICES, default="", blank=True)

    fen = models.CharField(
        max_length=120,
        default="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
    )
    moves_san = models.JSONField(default=list, blank=True)
    moves_uci = models.JSONField(default=list, blank=True)
    last_move_uci = models.CharField(max_length=10, blank=True, default="")
    move_count = models.PositiveIntegerField(default=0)

    # Time control (seconds; 0 means unlimited)
    time_control_seconds = models.PositiveIntegerField(default=300)
    increment_seconds = models.PositiveIntegerField(default=3)
    white_time_left = models.FloatField(default=300.0)
    black_time_left = models.FloatField(default=300.0)
    turn_started_at = models.DateTimeField(null=True, blank=True)

    white_rating_before = models.IntegerField(default=1200)
    black_rating_before = models.IntegerField(default=1200)
    white_rating_change = models.IntegerField(default=0)
    black_rating_change = models.IntegerField(default=0)

    is_private = models.BooleanField(default=False)
    is_rated = models.BooleanField(default=True)

    draw_offer_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="draw_offers",
    )
    rematch_offer_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="rematch_offers",
    )
    rematch_game_code = models.CharField(max_length=12, blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.code:
            for _ in range(10):
                candidate = generate_game_code()
                if not ChessGame.objects.filter(code=candidate).exists():
                    self.code = candidate
                    break
        super().save(*args, **kwargs)

    @property
    def current_turn(self) -> str:
        parts = self.fen.split()
        return parts[1] if len(parts) > 1 else "w"

    @property
    def time_control_label(self) -> str:
        if self.time_control_seconds == 0:
            return "Unlimited"
        mins = self.time_control_seconds // 60
        if self.time_control_seconds < 60:
            base = f"{self.time_control_seconds}s"
        else:
            base = f"{mins}"
        return f"{base}+{self.increment_seconds}" if self.increment_seconds else f"{base} min"

    @property
    def time_category(self) -> str:
        s = self.time_control_seconds
        if s == 0:
            return "Unlimited"
        if s < 180:
            return "Bullet"
        if s < 600:
            return "Blitz"
        return "Rapid"

    @property
    def reason_label(self) -> str:
        return dict(self.REASON_CHOICES).get(self.result_reason, self.result_reason.replace("_", " ").title())

    def get_effective_clocks(self):
        """Return (white_left, black_left) accounting for currently running clock."""
        w = float(self.white_time_left)
        b = float(self.black_time_left)
        if self.status == "active" and self.time_control_seconds > 0 and self.turn_started_at and self.move_count > 0:
            elapsed = max(0.0, (timezone.now() - self.turn_started_at).total_seconds())
            if self.current_turn == "w":
                w = max(0.0, w - elapsed)
            else:
                b = max(0.0, b - elapsed)
        return round(w, 2), round(b, 2)

    def __str__(self):
        w = self.white_player.username if self.white_player else "?"
        b = self.black_player.username if self.black_player else "?"
        return f"Game {self.code}: {w} vs {b} [{self.status}]"


class ChessMove(models.Model):
    game = models.ForeignKey(ChessGame, on_delete=models.CASCADE, related_name="moves")
    ply = models.PositiveIntegerField()
    uci = models.CharField(max_length=10)
    san = models.CharField(max_length=16)
    fen_after = models.CharField(max_length=120)
    moved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    time_left_after = models.FloatField(default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["ply"]
        unique_together = ("game", "ply")

    def __str__(self):
        return f"{self.game.code} #{self.ply}: {self.san}"


class ChatMessage(models.Model):
    game = models.ForeignKey(ChessGame, on_delete=models.CASCADE, related_name="chat_messages")
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    text = models.CharField(max_length=240)
    is_system = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class MatchmakingTicket(models.Model):
    player = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="matchmaking_ticket",
    )
    time_control_seconds = models.PositiveIntegerField(default=300)
    increment_seconds = models.PositiveIntegerField(default=3)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class Puzzle(models.Model):
    title = models.CharField(max_length=100)
    fen = models.CharField(max_length=120)
    solution_uci = models.CharField(max_length=120, help_text="Space-separated UCI moves")
    rating = models.IntegerField(default=1000)
    theme = models.CharField(max_length=50, default="Tactics")
    hint = models.CharField(max_length=200, blank=True, default="")
    difficulty = models.CharField(max_length=20, default="Easy")

    class Meta:
        ordering = ["rating", "id"]

    def __str__(self):
        return f"{self.title} ({self.rating})"
