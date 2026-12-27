"""Formulaire d'inscription."""

from django.contrib.auth.forms import UserCreationForm

from comptes.models import Utilisateur


class InscriptionForm(UserCreationForm):
    """Celui de Django (hachage et contrôle du mot de passe compris), branché sur notre modèle."""

    class Meta:
        model = Utilisateur
        fields = ["username"]
