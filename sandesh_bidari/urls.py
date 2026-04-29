"""Root URL configuration for sandesh_bidari."""

from django.contrib import admin
from django.urls import include, path

from studio.views import secure_media_file

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("studio.urls")),
    path("", include("payments.urls")),
    path("", include("face_delivery.urls")),
    path("media/<path:path>", secure_media_file, name="secure_media_file"),
]
