from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("ludo/", include("ludo_app.urls")),
    path("", include("chess_app.urls")),
]
