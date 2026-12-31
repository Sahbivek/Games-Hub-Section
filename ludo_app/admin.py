from django.contrib import admin
from django.utils import timezone

from .models import LudoGame, LudoPointTransaction, LudoProfile, LudoSeat, OrganizationGiftClaim


@admin.register(LudoProfile)
class LudoProfileAdmin(admin.ModelAdmin):
    list_display = (
        "player",
        "points",
        "highest_points_reached",
        "wins",
        "losses",
        "games_played",
        "win_rate",
        "total_captures",
        "total_gifts_claimed",
    )
    search_fields = ("player__username", "player__email", "player__phone_number")
    ordering = ("-points", "-wins")


class LudoSeatInline(admin.TabularInline):
    model = LudoSeat
    extra = 0
    readonly_fields = ("player", "color", "seat_order", "placement", "points_delta", "forfeited", "joined_at")


@admin.register(LudoGame)
class LudoGameAdmin(admin.ModelAdmin):
    list_display = ("code", "mode", "status", "is_private", "winner", "points_settled", "created_at")
    list_filter = ("mode", "status", "points_settled", "is_private")
    search_fields = ("code", "created_by__username", "winner__username")
    inlines = [LudoSeatInline]


@admin.register(LudoPointTransaction)
class LudoPointTransactionAdmin(admin.ModelAdmin):
    list_display = ("created_at", "player", "tx_type", "delta", "balance_after", "reason")
    list_filter = ("tx_type",)
    search_fields = ("player__username", "reason")
    readonly_fields = ("player", "game", "tx_type", "delta", "balance_after", "reason", "created_at")

    def has_add_permission(self, request):
        return False


@admin.register(OrganizationGiftClaim)
class OrganizationGiftClaimAdmin(admin.ModelAdmin):
    list_display = ("created_at", "player", "points_spent", "contact_email", "contact_phone", "status", "reviewed_at")
    list_filter = ("status",)
    search_fields = ("player__username", "contact_email", "contact_phone")
    actions = ["approve_claims", "mark_delivered"]

    @admin.action(description="Approve selected Organization Gift claims")
    def approve_claims(self, request, queryset):
        queryset.update(status="approved", reviewed_at=timezone.now())

    @admin.action(description="Mark selected claims as Delivered")
    def mark_delivered(self, request, queryset):
        queryset.update(status="delivered", reviewed_at=timezone.now())
