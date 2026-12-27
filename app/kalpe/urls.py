"""Adresses de l'application."""

from django.urls import include, path

# Page 400 à part : elle explique la limite quand un envoi contient trop de fichiers
handler400 = "depenses.views.demande_refusee"

urlpatterns = [
    path("", include("comptes.urls")),
    path("", include("depenses.urls")),
]
