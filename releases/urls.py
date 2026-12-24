from django.urls import path, re_path

from . import views

CODE = r"(?P<code>\d{1,3}[A-Z]\d{1,5})"
urlpatterns = [
    path("api/v1/", views.api_index, name="api-index"),
    path("api/v1/dossiers/", views.api_dossiers, name="api-dossiers"),
    re_path(rf"^api/v1/dossiers/{CODE}/$", views.api_dossier, name="api-dossier"),
    path("api/v1/releases/", views.api_releases, name="api-releases"),
    re_path(r"^api/v1/releases/(?P<number>\d{1,9})/$", views.api_release, name="api-release"),
    re_path(r"^r/(?P<number>\d{1,9})/$", views.release_redirect, name="release-short"),
    re_path(rf"^r/(?P<number>\d{{1,9}})/d/{CODE}/$", views.release_page, name="release"),
]
