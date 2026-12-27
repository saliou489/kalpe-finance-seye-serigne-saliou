"""Adresses des comptes."""

from django.contrib.auth.decorators import login_not_required
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from comptes.views import inscription

connexion = LoginView.as_view(template_name="comptes/connexion.html", redirect_authenticated_user=True)

urlpatterns = [
    path("inscription/", inscription, name="inscription"),
    path("connexion/", connexion, name="connexion"),
    # Ouverte au visiteur : se déconnecter deux fois (deux onglets) ramène simplement à la connexion
    path("deconnexion/", login_not_required(LogoutView.as_view()), name="deconnexion"),
]
