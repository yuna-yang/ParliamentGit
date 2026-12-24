from django.urls import path

from . import views

urlpatterns = [
    path("corrections/", views.corrections, name="corrections"),
    path("report/", views.report, name="report"),
    path("report/sent/", views.report_sent, name="report-sent"),
]
