"""Utilisateur de l'application."""

from django.contrib.auth.models import AbstractUser


class Utilisateur(AbstractUser):
    """Identique à celui de Django. Il existe car en changer après la première migration est très lourd."""
