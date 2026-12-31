"""Contrôle à la main sur les 40 vrais fichiers (commande dans le README). Sauté si data/ est absent."""

import re
from collections import defaultdict

import pandas as pd
import pytest
from django.contrib.auth import get_user_model

from depenses import corrections, plafonds
from depenses.classement import charger_modele
from depenses.importation import importer_releve
from depenses.models import Categorie, Transaction
from depenses.tableau import construire_tableau
from ml import categorisation, config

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


def test_les_1915_operations_sont_classees():
    importer_tout()
    champs = ["libelle", "montant_fcfa", "sens", "source", "categorie_id", "score_confiance", "origine_categorie"]
    # Trié par clé : le tirage des exemples reste le même d'une base à l'autre
    t = pd.DataFrame(Transaction.objects.order_by("utilisateur__username", "source", "cle_doublon").values(*champs))
    assert len(t) == 1915 and t.notna().all(axis=None)
    assert t["score_confiance"].between(0, 1).all() and set(t["origine_categorie"]) == {"modele"}

    # L'application et ml/ donnent la même réponse
    categories, scores = categorisation.predire(charger_modele(), t[categorisation.COLONNES])
    assert (t["categorie_id"] == categories).all() and t["score_confiance"].tolist() == pytest.approx(scores.tolist())

    t["a_verifier"] = t["score_confiance"] < config.SCORE_A_VERIFIER
    assert t["a_verifier"].sum() == Transaction.objects.a_verifier().count()
    par_categorie = t.groupby("categorie_id")["a_verifier"].agg(operations="size", a_verifier="sum")
    print("\n", par_categorie.sort_values("operations", ascending=False).to_string())
    print(f"À vérifier : {t['a_verifier'].sum()} sur {len(t)}, soit {100 * t['a_verifier'].mean():.1f} %")
    print(t.sample(15, random_state=config.GRAINE).drop(columns="origine_categorie").to_string(index=False))


def test_parcours_de_demonstration_ef6():
    """Celui du README : corriger « CB Marché Mermoz 4 » dans le premier relevé Wave, voir l'effet dans le second."""
    awa, moussa = [get_user_model().objects.create_user(nom) for nom in ("awa", "moussa")]
    premier, second = [(EXPORTS / f"U0601_wave_{nom}.csv").read_bytes() for nom in ("2026T1", "mars_juin")]

    def mermoz(utilisateur):
        operations = Transaction.objects.pour(utilisateur).filter(libelle_normalise__contains="mermoz 4")
        return [(t.libelle, t.categorie_id, t.origine_categorie) for t in operations.order_by("date_heure")]

    for utilisateur in (awa, moussa):
        importer_releve(utilisateur, "w1.csv", premier)
    assert mermoz(awa) == [("CB Macrhe Mermoz 4", "ALIM", "modele"), ("CB Marché Mermoz 4", "ALIM", "modele")]
    correction = corrections.corriger(Transaction.objects.pour(awa).get(libelle="CB Marché Mermoz 4"),
                                      Categorie.objects.get(code="FAMILLE"))
    # La faute de frappe est reconnue et proposée, mais pas changée
    assert [t.libelle for t in corrections.operations_a_changer(correction)] == ["CB Macrhe Mermoz 4"]

    for utilisateur in (awa, moussa):
        importer_releve(utilisateur, "w2.csv", second)
    assert mermoz(awa) == [
        ("CB Macrhe Mermoz 4", "ALIM", "modele"), ("CB Marché Mermoz 4", "FAMILLE", "correction"),
        ("Achat Marche Mermoz 4", "FAMILLE", "correction"), ("Marché Mermoz 4", "FAMILLE", "correction")]
    assert {categorie for _, categorie, _ in mermoz(moussa)} == {"ALIM"}


def alertes_de_juin(utilisateur, marge, monkeypatch):
    """Alertes de juin 2026 si l'utilisateur accepte toutes les propositions, calculées avec cette marge."""
    monkeypatch.setattr(config, "MARGE_PLAFOND", marge)
    formulaire, _ = plafonds.formulaire_de(utilisateur)
    plafonds.enregistrer(utilisateur, {ligne["code"]: ligne["propose"] for ligne in formulaire})
    return construire_tableau(utilisateur, {})["alertes"]


def test_alertes_avec_les_plafonds_proposes(monkeypatch):
    """Mesure de D-30, sur les 10 utilisateurs de démonstration."""
    importer_tout()
    lignes = []
    for utilisateur in get_user_model().objects.filter(username__startswith="U06").order_by("username"):
        alertes = alertes_de_juin(utilisateur, 10, monkeypatch)
        depasses = [a for a in alertes if a["etat"] == plafonds.DEPASSE]
        lignes.append({
            "utilisateur": utilisateur.username, "alertes": len(alertes), "dépassé": len(depasses),
            "presque": len(alertes) - len(depasses), "risque": sum(a["risque"] for a in alertes),
            "dont loyer": sum(a["code"] == "LOGEM" for a in alertes),
            "dépassé de plus de 5 000": sum(a["depassement"] > 5000 for a in depasses),
            "marge 50 %": len(alertes_de_juin(utilisateur, 50, monkeypatch)),
        })
    bilan = pd.DataFrame(lignes).set_index("utilisateur")
    bilan.loc["Total"] = bilan.sum()
    print("\n" + bilan.to_string())
    assert len(lignes) == 10
    assert bilan["risque"].sum() == 0  # un plafond proposé est toujours au-dessus de la prévision
