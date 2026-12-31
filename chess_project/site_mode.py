"""Host- and env-aware site mode helpers to run Ludo Nepal & ChessArena on separate domains."""

from django.conf import settings


def is_ludo_site(request=None) -> bool:
    """Return True when serving the dedicated Ludo Nepal domain/service."""
    if request is not None:
        host = (request.get_host() or "").lower()
        if "ludo" in host:
            return True
    return getattr(settings, "SITE_MODE", "chess") == "ludo"


def root_view(request):
    """Serve Ludo Nepal lobby at '/' on the Ludo domain, and ChessArena at '/' on the Chess domain."""
    if is_ludo_site(request):
        from ludo_app.views import ludo_lobby_view

        return ludo_lobby_view(request)
    from chess_app.views import home_view

    return home_view(request)
