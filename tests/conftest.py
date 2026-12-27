"""Comptes de test partagés par les tests de l'application.

Django s'importe dans la fixture, pas en tête : les tests de ml/ et des lecteurs tournent aussi sans lui.
"""

import pytest


def creer_compte(nom):
    from django.contrib.auth import get_user_model

    # Sans mot de passe : le hachage est lent par sécurité, et seuls les tests de connexion en ont besoin
    return get_user_model().objects.create_user(nom)


@pytest.fixture
def awa(db):
    return creer_compte("awa")


@pytest.fixture
def moussa(db):
    return creer_compte("moussa")


@pytest.fixture
def client_awa(client, awa):
    client.force_login(awa)
    return client
