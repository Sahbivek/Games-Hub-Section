import os
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "chess_project.settings")

django_asgi_app = get_asgi_application()

from chess_project.startup import run_render_startup_tasks  # noqa: E402

run_render_startup_tasks()

from channels.auth import AuthMiddlewareStack  # noqa: E402
from channels.routing import ProtocolTypeRouter, URLRouter  # noqa: E402
from channels.security.websocket import AllowedHostsOriginValidator  # noqa: E402
from chess_app.routing import websocket_urlpatterns as chess_ws_patterns  # noqa: E402
from ludo_app.routing import websocket_urlpatterns as ludo_ws_patterns  # noqa: E402

application = ProtocolTypeRouter(
    {
        "http": django_asgi_app,
        "websocket": AllowedHostsOriginValidator(
            AuthMiddlewareStack(
                URLRouter(chess_ws_patterns + ludo_ws_patterns)
            )
        ),
    }
)
