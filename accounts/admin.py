from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Player, SecurityAuditLog, VerificationOTP


@admin.register(Player)
class PlayerAdmin(UserAdmin):
    list_display = (
        "username",
        "email",
        "email_verified",
        "phone_number",
        "phone_verified",
        "country",
        "rating",
        "wins",
        "losses",
        "last_seen",
    )
    list_filter = ("country", "is_staff", "email_verified", "phone_verified")
    search_fields = ("username", "email", "phone_number")
    fieldsets = UserAdmin.fieldsets + (
        (
            "Player Profile & Security",
            {
                "fields": (
                    "phone_number",
                    "email_verified",
                    "email_verified_at",
                    "phone_verified",
                    "phone_verified_at",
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


@admin.register(VerificationOTP)
class VerificationOTPAdmin(admin.ModelAdmin):
    list_display = ("player", "channel", "destination", "attempts", "consumed", "expires_at", "created_at")
    list_filter = ("channel", "consumed")
    readonly_fields = ("code_hash", "salt", "created_at")


@admin.register(SecurityAuditLog)
class SecurityAuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "event", "player", "identifier", "ip_address", "details")
    list_filter = ("event",)
    search_fields = ("identifier", "ip_address", "details", "player__username")
    readonly_fields = ("created_at", "event", "player", "identifier", "ip_address", "details")

    def has_add_permission(self, request):
        return False
