"""Host-, path-, and env-aware site mode helpers for Ludo Nepal & ChessArena."""

from django.conf import settings


def is_ludo_site(request=None) -> bool:
    """Return True when serving the Ludo Nepal domain, SITE_MODE=ludo, or any /ludo/ page."""
    if request is not None:
        host = (request.get_host() or "").lower()
        path = (request.path or "").lower()
        if "ludo" in host or path.startswith("/ludo"):
            return True
    return getattr(settings, "SITE_MODE", "chess") == "ludo"


def root_view(request):
    """Serve Ludo Nepal lobby at '/' on the Ludo domain, and ChessArena at '/' on the Chess domain."""
    if is_ludo_site(request):
        from ludo_app.views import ludo_lobby_view

        return ludo_lobby_view(request)
    from chess_app.views import home_view

    return home_view(request)
