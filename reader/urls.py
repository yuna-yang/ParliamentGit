from django.urls import re_path

from . import views

urlpatterns = [
    re_path(r"^d/(?P<code>\d{1,3}[A-Z]\d{1,5})/$", views.dossier_overview, name="dossier"),
]
