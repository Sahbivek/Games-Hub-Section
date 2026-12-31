from django.contrib import admin

from .models import ChatMessage, ChessGame, ChessMove, Puzzle


@admin.register(ChessGame)
class ChessGameAdmin(admin.ModelAdmin):
    list_display = ("code", "white_player", "black_player", "status", "result", "result_reason", "time_control_seconds", "created_at")
    list_filter = ("status", "result_reason", "is_private")
    search_fields = ("code", "white_player__username", "black_player__username")


@admin.register(ChessMove)
class ChessMoveAdmin(admin.ModelAdmin):
    list_display = ("game", "ply", "san", "uci", "moved_by", "created_at")


@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ("game", "sender", "text", "is_system", "created_at")


@admin.register(Puzzle)
class PuzzleAdmin(admin.ModelAdmin):
    list_display = ("title", "rating", "theme", "difficulty")
