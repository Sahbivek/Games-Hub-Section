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
