from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone

from .countries import COUNTRY_CHOICES, get_country_flag_url, get_country_name, normalize_phone

AVATAR_COLORS = [
    "#81b64c",
    "#3b82f6",
    "#f59e0b",
    "#ef4444",
    "#8b5cf6",
    "#ec4899",
    "#14b8a6",
    "#f97316",
]


class Player(AbstractUser):
    email = models.EmailField(unique=True, null=True, blank=True, verbose_name="Email address")
    phone_number = models.CharField(
        max_length=25,
        unique=True,
        null=True,
        blank=True,
        verbose_name="Mobile number",
    )
    country = models.CharField(
        max_length=2,
        choices=COUNTRY_CHOICES,
        default="US",
        db_index=True,
    )
    rating = models.IntegerField(default=1200, db_index=True)
    wins = models.PositiveIntegerField(default=0)
    losses = models.PositiveIntegerField(default=0)
    draws = models.PositiveIntegerField(default=0)
    current_streak = models.IntegerField(default=0)
    best_streak = models.PositiveIntegerField(default=0)
    avatar_color = models.CharField(max_length=7, default="#81b64c")
    bio = models.CharField(max_length=160, blank=True, default="")
    last_seen = models.DateTimeField(default=timezone.now)
    email_verified = models.BooleanField(default=False)
    phone_verified = models.BooleanField(default=False)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    phone_verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-rating", "-wins", "username"]

    def save(self, *args, **kwargs):
        if self.email == "":
            self.email = None
        elif self.email:
            self.email = self.email.strip().lower()

        if self.phone_number == "":
            self.phone_number = None
        elif self.phone_number:
            self.phone_number = normalize_phone(self.phone_number) or None

        if not self.avatar_color:
            idx = sum(ord(c) for c in (self.username or "a")) % len(AVATAR_COLORS)
            self.avatar_color = AVATAR_COLORS[idx]
        super().save(*args, **kwargs)

    @property
    def country_name(self) -> str:
        return get_country_name(self.country)

    @property
    def country_flag_url(self) -> str:
        return get_country_flag_url(self.country)

    @property
    def total_games(self) -> int:
        return self.wins + self.losses + self.draws

    @property
    def win_rate(self) -> float:
        total = self.total_games
        if total == 0:
            return 0.0
        return round((self.wins / total) * 100, 1)

    @property
    def initials(self) -> str:
        return (self.username[:2] if self.username else "PL").upper()

    @property
    def is_online(self) -> bool:
        return (timezone.now() - self.last_seen).total_seconds() < 300

    @property
    def is_contact_verified(self) -> bool:
        return bool(self.email_verified or self.phone_verified)

    def mark_channel_verified(self, channel: str):
        now = timezone.now()
        if channel == "email" and self.email:
            self.email_verified = True
            self.email_verified_at = now
            self.save(update_fields=["email_verified", "email_verified_at"])
        elif channel == "phone" and self.phone_number:
            self.phone_verified = True
            self.phone_verified_at = now
            self.save(update_fields=["phone_verified", "phone_verified_at"])

    def record_result(self, outcome: str, new_rating: int):
        """outcome is 'win', 'loss', or 'draw'."""
        self.rating = max(100, int(new_rating))
        if outcome == "win":
            self.wins += 1
            self.current_streak = self.current_streak + 1 if self.current_streak >= 0 else 1
            if self.current_streak > self.best_streak:
                self.best_streak = self.current_streak
        elif outcome == "loss":
            self.losses += 1
            self.current_streak = self.current_streak - 1 if self.current_streak <= 0 else -1
        else:
            self.draws += 1
            self.current_streak = 0
        self.save(update_fields=["rating", "wins", "losses", "draws", "current_streak", "best_streak"])

    def to_public_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "country": self.country,
            "country_name": self.country_name,
            "country_flag_url": self.country_flag_url,
            "rating": self.rating,
            "wins": self.wins,
            "losses": self.losses,
            "draws": self.draws,
            "win_rate": self.win_rate,
            "avatar_color": self.avatar_color,
            "initials": self.initials,
        }

    def __str__(self):
        return f"{self.username} ({self.country}, {self.rating})"


class VerificationOTP(models.Model):
    """Short-lived, HMAC-hashed 6-digit OTP for Email or Mobile verification."""

    CHANNEL_CHOICES = [
        ("email", "Email Address"),
        ("phone", "Mobile Number"),
    ]

    player = models.ForeignKey(Player, on_delete=models.CASCADE, related_name="verification_otps")
    channel = models.CharField(max_length=10, choices=CHANNEL_CHOICES)
    destination = models.CharField(max_length=254)
    code_hash = models.CharField(max_length=64)
    salt = models.CharField(max_length=32)
    attempts = models.PositiveSmallIntegerField(default=0)
    consumed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["player", "channel", "consumed"]),
        ]

    @property
    def is_expired(self) -> bool:
        return timezone.now() >= self.expires_at

    def __str__(self):
        return f"OTP({self.player.username}, {self.channel}, consumed={self.consumed})"


class SecurityAuditLog(models.Model):
    """Immutable security activity log for accounts & organization reward audits."""

    EVENT_CHOICES = [
        ("signup", "Account Created"),
        ("login_success", "Login Success"),
        ("login_failed", "Login Failed"),
        ("login_locked", "Account Temporarily Locked"),
        ("logout", "Logged Out"),
        ("otp_sent", "Verification Code Sent"),
        ("otp_verified", "Contact Verified"),
        ("otp_failed", "Verification Code Failed"),
        ("gift_claim", "Organization Gift Claimed"),
    ]

    player = models.ForeignKey(
        Player,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="security_logs",
    )
    identifier = models.CharField(max_length=254, blank=True, default="")
    event = models.CharField(max_length=32, choices=EVENT_CHOICES, db_index=True)
    ip_address = models.CharField(max_length=64, blank=True, default="")
    details = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        who = self.player.username if self.player else (self.identifier or "unknown")
        return f"[{self.event}] {who} ({self.ip_address})"
