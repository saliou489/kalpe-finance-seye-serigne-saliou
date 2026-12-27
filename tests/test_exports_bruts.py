"""Contrôle à la main sur les 40 vrais fichiers (commande dans le README). Sauté si data/ est absent."""

import re
from collections import defaultdict

import pytest
from django.contrib.auth import get_user_model

from depenses.importation import importer_releve
from depenses.models import Transaction
from ml import config

EXPORTS = config.DONNEES / "exports_bruts"

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(not EXPORTS.is_dir(), reason="data/ absent : contrôle à lancer sur le PC"),
]

# Comptés à part par la session de pilotage (C05, §4) : (lignes lues, doublons, opérations)
CONTROLE = {"Wave": (1220, 172, 1048), "Orange Money": (631, 0, 631), "Banque": (236, 0, 236)}


def importer_tout():
    totaux, rejetees = defaultdict(lambda: [0, 0, 0]), 0
    for fichier in sorted(EXPORTS.glob("*.csv")):
        nom = re.match(r"U\d+", fichier.name).group()
        utilisateur, _ = get_user_model().objects.get_or_create(username=nom)
        bilan = importer_releve(utilisateur, fichier.name, fichier.read_bytes())
        rejetees += bilan.nb_rejetees
        lues = bilan.nb_ajoutees + bilan.nb_doublons + bilan.nb_rejetees
        for i, nombre in enumerate((lues, bilan.nb_doublons, bilan.nb_ajoutees)):
            totaux[bilan.source][i] += nombre
    return {source: tuple(t) for source, t in totaux.items()}, rejetees


def test_les_40_fichiers():
    assert len(list(EXPORTS.glob("*.csv"))) == 40
    totaux, rejetees = importer_tout()
    print("\nPremier import (lues, doublons, ajoutées) :", totaux, "rejetées :", rejetees)
    assert (totaux, rejetees) == (CONTROLE, 0)
    assert Transaction.objects.count() == 1915

    totaux, rejetees = importer_tout()
    print("Second import (lues, doublons, ajoutées) :", totaux, "rejetées :", rejetees)
    assert (totaux, rejetees) == ({s: (lues, lues, 0) for s, (lues, _, _) in CONTROLE.items()}, 0)
    assert Transaction.objects.count() == 1915
