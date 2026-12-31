from django.urls import re_path

from . import consumers

websocket_urlpatterns = [
    re_path(r"^ws/ludo/(?P<code>[A-Za-z0-9]+)/$", consumers.LudoGameConsumer.as_asgi()),
]
