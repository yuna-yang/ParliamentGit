from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("review/", admin.site.urls),
    path("", include("releases.urls")),
    path("", include("reader.urls")),
]
