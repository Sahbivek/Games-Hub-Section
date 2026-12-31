from chess_project.site_mode import is_ludo_site

from .countries import COUNTRIES


def global_context(request):
    """Provides shared country list, site mode branding, and lightweight live counts."""
    ludo_mode = is_ludo_site(request)
    online_count = 0
    active_games_count = 0
    try:
        from datetime import timedelta
        from django.utils import timezone

        from chess_app.models import ChessGame
        from ludo_app.models import LudoGame

        from .models import Player

        online_count = Player.objects.filter(last_seen__gte=timezone.now() - timedelta(minutes=10)).count()
        if ludo_mode:
            active_games_count = LudoGame.objects.filter(status="active").count()
        else:
            active_games_count = ChessGame.objects.filter(status="active").count()
    except Exception:
        pass

    return {
        "ALL_COUNTRIES": COUNTRIES,
        "ONLINE_PLAYERS_COUNT": online_count,
        "ACTIVE_GAMES_COUNT": active_games_count,
        "IS_LUDO_SITE": ludo_mode,
        "SITE_BRAND_NAME": "Ludo Nepal" if ludo_mode else "ChessArena",
    }
