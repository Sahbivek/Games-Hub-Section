from .countries import COUNTRIES


def global_context(request):
    """Provides shared country list and lightweight live counts to all templates."""
    online_count = 0
    active_games_count = 0
    try:
        from django.utils import timezone
        from datetime import timedelta
        from .models import Player
        from chess_app.models import ChessGame

        online_count = Player.objects.filter(last_seen__gte=timezone.now() - timedelta(minutes=10)).count()
        active_games_count = ChessGame.objects.filter(status="active").count()
    except Exception:
        pass

    return {
        "ALL_COUNTRIES": COUNTRIES,
        "ONLINE_PLAYERS_COUNT": online_count,
        "ACTIVE_GAMES_COUNT": active_games_count,
    }
