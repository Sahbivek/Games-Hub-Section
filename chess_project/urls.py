from django.contrib import admin
from django.urls import include, path

from .site_mode import root_view

urlpatterns = [
    path("", root_view, name="site_root"),
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("ludo/", include("ludo_app.urls")),
    path("", include("chess_app.urls")),
]
