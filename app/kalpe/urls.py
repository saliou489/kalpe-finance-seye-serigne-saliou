"""Adresses de l'application."""

from django.urls import include, path

urlpatterns = [
    path("", include("comptes.urls")),
    path("", include("depenses.urls")),
]
