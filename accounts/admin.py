from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Player


@admin.register(Player)
class PlayerAdmin(UserAdmin):
    list_display = ("username", "email", "phone_number", "country", "rating", "wins", "losses", "draws", "last_seen")
    list_filter = ("country", "is_staff")
    search_fields = ("username", "email", "phone_number")
    fieldsets = UserAdmin.fieldsets + (
        (
            "ChessArena Profile",
            {
                "fields": (
                    "phone_number",
                    "country",
                    "rating",
                    "wins",
                    "losses",
                    "draws",
                    "current_streak",
                    "best_streak",
                    "avatar_color",
                    "bio",
                    "last_seen",
                )
            },
        ),
    )
