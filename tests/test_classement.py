"""Catégorie et score dans l'application (EF5), et pannes visibles dans le terminal."""

import io
import logging
import time

import pandas as pd
import pytest
from django.core.management import call_command

from depenses import classement
from depenses.importation import importer_releve
from depenses.models import Import, Transaction
from ml import categorisation, config
from test_application import creer_transaction
from test_import import DONNEES, envoyer, releve_wave

pytestmark = pytest.mark.django_db

RELEVES = ["wave_janvier_mars.csv", "orange_money.csv", "banque.csv"]


@pytest.fixture
def journal(monkeypatch):
    """Ce que l'application écrit dans le terminal, avec sa vraie configuration."""
    [terminal] = [h for h in logging.getLogger().handlers if h.name == "terminal"]
    sortie = io.StringIO()
    monkeypatch.setattr(terminal, "stream", sortie)
    return sortie


@pytest.fixture
def modele_oublie():
    """Comme un serveur qui vient de démarrer, avant et après le test."""
    classement.charger_modele.cache_clear()
    yield
    classement.charger_modele.cache_clear()


@pytest.fixture(params=["absent", "abîmé", "autre objet"])
def sans_modele(request, monkeypatch, tmp_path, modele_oublie):
    import joblib

    chemin = tmp_path / "modele.joblib"
    if request.param == "abîmé":
        chemin.write_bytes(config.MODELE.read_bytes()[:50_000])  # copie interrompue
    elif request.param == "autre objet":
        joblib.dump({"ce n'est": "pas un modèle"}, chemin)
    monkeypatch.setattr(config, "MODELE", chemin)


def importer(utilisateur, nom):
    return importer_releve(utilisateur, nom, (DONNEES / nom).read_bytes())


# --- Classement à l'import


def test_toute_operation_importee_a_categorie_score_et_origine(awa):
    for nom in RELEVES:
        importer(awa, nom)
    operations = Transaction.objects.pour(awa)
    assert operations.count() == 11
    for t in operations:
        assert t.categorie_id and 0 <= t.score_confiance <= 1 and t.origine_categorie == "modele"


def test_meme_reponse_dans_l_application_et_dans_ml(awa):
    importer(awa, "orange_money.csv")
    operations = list(Transaction.objects.pour(awa))
    t = pd.DataFrame([(o.libelle, o.montant_fcfa, o.sens) for o in operations], columns=categorisation.COLONNES)
    categories, scores = categorisation.predire(classement.charger_modele(), t)
    assert [o.categorie_id for o in operations] == categories.tolist()
    assert [o.score_confiance for o in operations] == pytest.approx(scores.tolist())


def test_un_doublon_ne_change_pas_une_operation_deja_classee(awa):
    importer(awa, "orange_money.csv")
    Transaction.objects.pour(awa).update(categorie="LOISIR", score_confiance=None, origine_categorie="correction")
    bilan = importer(awa, "orange_money.csv")
    assert bilan.nb_doublons == 3 and bilan.classement == {"classees": 0, "a_verifier": 0}
    valeurs = Transaction.objects.pour(awa).values_list("categorie", "score_confiance", "origine_categorie")
    assert set(valeurs) == {("LOISIR", None, "correction")}


def test_modele_lu_une_seule_fois(awa, monkeypatch, modele_oublie):
    import joblib

    lectures, lire = [], joblib.load
    monkeypatch.setattr(joblib, "load", lambda chemin: lectures.append(chemin) or lire(chemin))
    for nom in RELEVES:
        importer(awa, nom)
    assert len(lectures) == 1


def test_1000_lignes_en_moins_de_10_secondes_meme_juste_apres_un_demarrage(client_awa, awa, modele_oublie):
    durees = []
    for lignes in (releve_wave(1000), releve_wave(1000).replace(b"WV", b"WX")):
        debut = time.perf_counter()
        envoyer(client_awa, ("w.csv", lignes))
        durees.append(time.perf_counter() - debut)
    assert Transaction.objects.pour(awa).exclude(categorie=None).count() == 2000
    assert max(durees) < 10  # exigence du cahier, catégorisation comprise


# --- Sans modèle


def test_import_possible_sans_modele(client_awa, awa, sans_modele, journal):
    page = envoyer(client_awa, ("om.csv", (DONNEES / "orange_money.csv").read_bytes())).content.decode()
    assert "om.csv" in page and Import.objects.pour(awa).get().nb_ajoutees == 3
    valeurs = Transaction.objects.pour(awa).values_list("categorie", "score_confiance", "origine_categorie")
    assert set(valeurs) == {(None, None, "")}
    assert "Non classée" in client_awa.get("/transactions/").content.decode()
    assert "Catégorisation arrêtée" in journal.getvalue() and str(config.MODELE) in journal.getvalue()


def test_demarrage_possible_sans_modele(awa, sans_modele, journal):
    creer_transaction(awa, categorie_id=None)
    call_command("classer_operations", stdout=io.StringIO())
    assert Transaction.objects.get().categorie is None and "Catégorisation arrêtée" in journal.getvalue()


def test_la_commande_classe_seulement_les_operations_sans_categorie(awa, moussa, settings):
    settings.LIGNES_PAR_LOT = 2  # plusieurs lots
    a_classer = [creer_transaction(u, f"n{i}", libelle="Taxi", categorie_id=None)
                 for i, u in enumerate([awa, moussa, awa, moussa, awa])]
    demo = creer_transaction(awa, "demo", libelle="Taxi", categorie_id="LOISIR")
    corrigee = creer_transaction(awa, "corrigee", libelle="Taxi", categorie_id="SANTE", origine_categorie="correction")
    for _ in range(2):  # rejouée à chaque démarrage
        call_command("classer_operations", stdout=io.StringIO())
        for t in a_classer:
            t.refresh_from_db()
            assert (t.categorie_id, t.origine_categorie) == ("TRANSP", "modele") and 0 <= t.score_confiance <= 1
        demo.refresh_from_db()
        corrigee.refresh_from_db()
        assert (demo.categorie_id, demo.score_confiance, demo.origine_categorie) == ("LOISIR", None, "")
        assert (corrigee.categorie_id, corrigee.origine_categorie) == ("SANTE", "correction")


# --- « À vérifier » (D-19)


@pytest.mark.parametrize("score, attendu", [(0.7999, True), (0.8, False), (0.8001, False), (0, True), (None, False)])
def test_seuil_identique_en_page_en_sql_et_en_json(client_awa, awa, score, attendu):
    t = creer_transaction(awa, score_confiance=score)
    assert t.a_verifier is attendu
    assert Transaction.objects.pour(awa).a_verifier().exists() is attendu
    assert client_awa.get(f"/api/transactions/{t.id}/").json()["a_verifier"] is attendu
    for adresse in ("/transactions/", f"/transactions/{t.id}/"):
        assert ('<span class="mention">à vérifier</span>' in client_awa.get(adresse).content.decode()) is attendu


@pytest.mark.parametrize("score, affiche", [(0.7999, 79), (0.8, 80), (0.29, 29), (0.999, 99), (1, 100), (None, None)])
def test_pourcentage_arrondi_vers_le_bas(score, affiche):
    assert Transaction(score_confiance=score).score_pourcent == affiche


def test_score_affiche_seulement_s_il_existe(client_awa, awa):
    creer_transaction(awa, "demo")
    assert "&nbsp;%" not in client_awa.get("/transactions/").content.decode()
    creer_transaction(awa, "modele", score_confiance=0.93, origine_categorie="modele")
    assert "93&nbsp;%" in client_awa.get("/transactions/").content.decode()


def test_filtre_limite_a_l_utilisateur_et_garde_d_une_page_a_l_autre(client_awa, awa, moussa, settings):
    settings.TRANSACTIONS_PAR_PAGE = 2
    for i in range(3):
        creer_transaction(awa, f"doute{i}", score_confiance=0.5)
    creer_transaction(awa, "sure", score_confiance=0.95)
    creer_transaction(moussa, "secret", score_confiance=0.5)
    premiere = client_awa.get("/transactions/?a_verifier=1").content.decode()
    assert "Toutes (4)" in premiere and "À vérifier (3)" in premiere
    assert 'href="?a_verifier=1&amp;page=2"' in premiere
    seconde = client_awa.get("/transactions/?a_verifier=1&page=2").content.decode()
    vues = premiere + seconde
    assert all(f"Boutique doute{i}" in vues for i in range(3))
    assert "Boutique sure" not in vues and "secret" not in vues


def test_filtre_sans_resultat(client_awa, awa):
    creer_transaction(awa, score_confiance=0.95)
    assert "Aucune opération à vérifier" in client_awa.get("/transactions/?a_verifier=1").content.decode()


def test_bilan_d_import_compte_les_classees_et_les_doutes(client_awa, awa):
    page = envoyer(client_awa, ("om.csv", (DONNEES / "orange_money.csv").read_bytes())).content.decode()
    assert "Classées" in page and "À vérifier" in page
    releve = Import.objects.pour(awa).get()
    doutes = [t for t in Transaction.objects.pour(awa) if t.a_verifier]
    assert releve.classement == {"classees": 3, "a_verifier": len(doutes)}
    Transaction.objects.pour(awa).update(score_confiance=0.5)
    assert "<dt>À vérifier</dt><dd>3</dd>" in client_awa.get(f"/imports/{releve.id}/").content.decode()


# --- Pannes visibles


def test_erreur_500_ecrite_dans_le_terminal_sans_secret(client, monkeypatch, journal, settings):
    def panne(*args, **kwargs):
        raise RuntimeError("cause de la panne")

    monkeypatch.setattr("comptes.views.login", panne)
    client.raise_request_exception = False
    mot_de_passe = "secret-saisi-2026"
    reponse = client.post("/inscription/", {"username": "fatou", "password1": mot_de_passe, "password2": mot_de_passe})
    assert reponse.status_code == 500 and "cause de la panne" not in reponse.content.decode()
    texte = journal.getvalue()
    assert "/inscription/" in texte and "Traceback" in texte and "RuntimeError: cause de la panne" in texte
    for secret in (mot_de_passe, settings.SECRET_KEY, settings.DATABASES["default"]["PASSWORD"]):
        assert secret and secret not in texte
