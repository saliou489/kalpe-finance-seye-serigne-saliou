"""Correction apprise dans l'application (EF6) : effet sur la suite, passé inchangé sans accord, cloisonnement."""

import time

import pytest
from django.core.management import call_command
from django.test import Client

from depenses import classement
from depenses.importation import importer_releve
from depenses.models import Correction, Transaction
from test_application import creer_transaction
from test_import import envoyer, releve_wave
from test_releves import WAVE

pytestmark = pytest.mark.django_db


def importer(utilisateur, *libelles, lot="A"):
    """Importe un relevé Wave avec ces libellés et rend les opérations, dans l'ordre."""
    lignes = [f"W{lot}{i},2026-01-05T10:00:00Z,{libelle},-1500,XOF\n" for i, libelle in enumerate(libelles)]
    importer_releve(utilisateur, "w.csv", (WAVE + "".join(lignes)).encode())
    return [Transaction.objects.pour(utilisateur).get(cle_doublon=f"W{lot}{i}") for i in range(len(libelles))]


def corriger(client, operation, categorie, **champs):
    return client.post(f"/transactions/{operation.id}/corriger/", {"categorie": categorie} | champs)


def categories(operations):
    for t in operations:
        t.refresh_from_db()
    return [t.categorie_id for t in operations]


# --- Effet sur les opérations suivantes


def test_correction_puis_nouvel_import(client_awa, awa, moussa):
    [premiere] = importer(awa, "Achat Boucherie Liberté")
    assert premiere.origine_categorie == "modele" and premiere.categorie_id != "FAMILLE"
    initiale = premiere.categorie_id
    corriger(client_awa, premiere, "FAMILLE")
    premiere.refresh_from_db()
    assert (premiere.categorie_id, premiere.score_confiance, premiere.origine_categorie) == ("FAMILLE", None, "correction")
    c = Correction.objects.pour(awa).get()
    assert (c.categorie_initiale_id, c.categorie_corrigee_id, c.retenue) == (initiale, "FAMILLE", True)

    variantes = ["Boucherie Liberté", "PAIEMENT MARCHAND BOUCHERIE LIBERTE", "Boucherie Lib.", "Bocuherie Liberté",
                 "CB Boucherie Liberté Pikine"]
    for t in importer(awa, *variantes, lot="B"):
        assert (t.categorie_id, t.score_confiance, t.origine_categorie) == ("FAMILLE", None, "correction"), t.libelle
    # Même relevé chez un autre utilisateur : le modèle répond, comme si de rien n'était
    for t in importer(moussa, *variantes, lot="B"):
        assert t.categorie_id != "FAMILLE" and t.origine_categorie == "modele"


def test_autre_commerce_et_autres_envois_inchanges(client_awa, awa):
    kane, envoi = importer(awa, "Groupe Kane", "Envoi 78*****34")
    corriger(client_awa, kane, "SANTE")
    corriger(client_awa, envoi, "SANTE")
    suite = importer(awa, "Groupe Kane 3", "Envoi 77*****16", "Envoi", "Envoi 78*****34", "CB GROUPE KANE", lot="B")
    assert [t.categorie_id == "SANTE" for t in suite] == [False, False, False, True, True]


def test_un_achat_corrige_ne_change_pas_un_revenu(client_awa, awa):  # D-23
    achat = creer_transaction(awa, "achat", libelle="CB Ets Sarr")
    ancien = creer_transaction(awa, "ancien", libelle="VIR recu ETS SARR", sens="credit", categorie_id="REVENU")
    assert corriger(client_awa, achat, "FAMILLE").url == "/transactions/"  # le revenu déjà importé n'est pas proposé
    lignes = "W1,2026-01-05T10:00:00Z,VIR recu ETS SARR,90000,XOF\nW2,2026-01-06T10:00:00Z,Achat Ets Sarr,-1500,XOF\n"
    importer_releve(awa, "w.csv", (WAVE + lignes).encode())
    revenu, suivant = [Transaction.objects.pour(awa).get(cle_doublon=cle) for cle in ("W1", "W2")]
    assert categories([ancien, revenu, suivant]) == ["REVENU", "REVENU", "FAMILLE"]
    assert (revenu.origine_categorie, suivant.origine_categorie) == ("modele", "correction")
    # Corriger le revenu ne remplace pas la préférence de l'achat
    corriger(client_awa, revenu, "EPARGNE")
    assert Correction.objects.pour(awa).filter(retenue=True).count() == 2


def test_libelle_trop_pauvre_corrige_sans_rien_retenir(client_awa, awa):
    [envoi] = importer(awa, "Envoi")
    page = client_awa.post(f"/transactions/{envoi.id}/corriger/", {"categorie": "SANTE"}, follow=True).content.decode()
    assert categories([envoi]) == ["SANTE"] and "les autres opérations ne changeront pas" in page
    assert "Aucune correction retenue" in client_awa.get("/corrections/").content.decode()


def test_la_derniere_correction_gagne(client_awa, awa):
    a, b = importer(awa, "Boucherie Liberté Pikine", "CB BOUCHERIE LIBERTE")
    corriger(client_awa, a, "FAMILLE")
    corriger(client_awa, b, "SANTE")
    assert Correction.objects.pour(awa).filter(retenue=True).count() == 1  # remplacée, pas ajoutée
    suite = importer(awa, "Boucherie Liberté", "Boucherie Liberté Pikine", lot="B")
    assert categories(suite) == ["SANTE", "SANTE"]


def test_confirmer_retire_a_verifier_et_vaut_preference(client_awa, awa):
    doute = creer_transaction(awa, libelle="Boucherie Liberté", categorie_id="SANTE", score_confiance=0.4,
                              origine_categorie="modele")
    corriger(client_awa, doute, "SANTE")
    doute.refresh_from_db()
    assert not doute.a_verifier and doute.origine_categorie == "correction"
    assert categories(importer(awa, "CB Boucherie Liberté")) == ["SANTE"]


def test_operation_non_classee_corrigee(client_awa, awa):
    t = creer_transaction(awa, categorie_id=None)
    assert "Non classée" in client_awa.get(f"/transactions/{t.id}/").content.decode()
    corriger(client_awa, t, "SANTE")
    assert categories([t]) == ["SANTE"] and Correction.objects.get().categorie_initiale is None


def test_les_corrections_marchent_sans_modele(client_awa, awa, monkeypatch):
    [t] = importer(awa, "Boucherie Liberté")
    corriger(client_awa, t, "FAMILLE")
    monkeypatch.setattr(classement, "modele_ou_rien", lambda: None)
    assert categories(importer(awa, "CB Boucherie Liberté", "Taxi", lot="B")) == ["FAMILLE", None]
    # La commande de démarrage applique aussi les corrections, chacun les siennes
    anciennes = [creer_transaction(awa, f"d{i}", libelle=nom, categorie_id=None)
                 for i, nom in enumerate(["Boucherie Liberté", "Taxi"])]
    call_command("classer_operations", verbosity=0)
    assert categories(anciennes) == ["FAMILLE", None]


# --- Le passé (D-21)


def test_le_passe_ne_change_pas_sans_accord(client_awa, awa):
    corrigee, a_la_main, passee, cochee, autre = importer(
        awa, "Boucherie Liberté", "BOUCHERIE LIBERTE PIKINE", "CB Boucherie Liberté", "Bocuherie Liberté", "Taxi")
    corriger(client_awa, a_la_main, "LOISIR")
    avant = categories([a_la_main, passee, cochee, autre])
    reponse = corriger(client_awa, corrigee, "FAMILLE")
    c = Correction.objects.pour(awa).get(retenue=True)
    assert reponse.url == f"/corrections/{c.id}/"
    page = client_awa.get(reponse.url)
    assert [t.id for t in page.context["operations"]] == [cochee.id, passee.id]
    assert "<strong>2</strong>" in page.content.decode()
    assert categories([a_la_main, passee, cochee, autre]) == avant  # voir n'est pas accepter

    # Une opération hors de la proposition n'est pas changée, même si son numéro est envoyé
    client_awa.post(reponse.url, {"operations": [cochee.id, a_la_main.id, autre.id, "x"]})
    assert categories([a_la_main, passee, cochee, autre]) == ["LOISIR", avant[1], "FAMILLE", avant[3]]
    cochee.refresh_from_db()
    assert (cochee.score_confiance, cochee.origine_categorie) == (None, "correction")


def test_retour_a_la_page_de_depart_s_il_n_y_a_rien_a_proposer(client_awa, awa):
    [t] = importer(awa, "Boucherie Liberté")
    assert corriger(client_awa, t, "FAMILLE", suite="/transactions/?a_verifier=1").url == "/transactions/?a_verifier=1"
    for ailleurs in ("https://exemple.test/", "//exemple.test/", "exemple", ""):
        assert corriger(client_awa, t, "FAMILLE", suite=ailleurs).url == "/transactions/"


@pytest.mark.parametrize("envoyee", ["", "INCONNUE", "\x00"])
def test_categorie_inconnue_refusee(client_awa, awa, envoyee):
    t = creer_transaction(awa)
    assert "Choisissez une catégorie" in client_awa.post(
        f"/transactions/{t.id}/corriger/", {"categorie": envoyee}, follow=True).content.decode()
    assert categories([t]) == ["ALIM"] and not Correction.objects.exists()


# --- Mes corrections


def test_preference_oubliee(client_awa, awa):
    [t] = importer(awa, "Boucherie Liberté")
    corriger(client_awa, t, "FAMILLE")
    c = Correction.objects.get()
    assert "Boucherie Liberté" in client_awa.get("/corrections/").content.decode()
    client_awa.post(f"/corrections/{c.id}/oublier/")
    assert "Aucune correction retenue" in client_awa.get("/corrections/").content.decode()
    [suivante] = importer(awa, "CB Boucherie Liberté", lot="B")
    assert suivante.origine_categorie == "modele"
    assert categories([t]) == ["FAMILLE"]  # le passé reste


def test_toutes_les_categories_proposees_en_liste_et_en_detail(client_awa, awa):
    t = creer_transaction(awa)
    for adresse in ("/transactions/", f"/transactions/{t.id}/"):
        page = client_awa.get(adresse).content.decode()
        assert page.count("<option ") == 15 and '<option value="ALIM" selected>' in page


# --- Cloisonnement (RV01 n° 6)


def test_corrections_d_un_autre_introuvables(client_awa, client, awa, moussa):
    t = creer_transaction(moussa, libelle="Garage Moussa")
    c = Correction.objects.create(utilisateur=moussa, transaction=t, libelle_normalise="garage moussa",
                                  categorie_initiale_id="ALIM", categorie_corrigee_id="LOISIR")
    assert corriger(client_awa, t, "SANTE").status_code == 404
    assert client_awa.get(f"/corrections/{c.id}/").status_code == 404
    assert client_awa.post(f"/corrections/{c.id}/", {"operations": [t.id]}).status_code == 404
    assert client_awa.post(f"/corrections/{c.id}/oublier/").status_code == 404
    assert "Garage Moussa" not in client_awa.get("/corrections/").content.decode()
    c.refresh_from_db()
    assert categories([t]) == ["ALIM"] and c.retenue and Correction.objects.count() == 1


def test_deux_utilisateurs_corrigent_le_meme_commerce(client_awa, awa, moussa):  # RV02 n° 3
    a_corriger, a_proposer = importer(awa, "Boucherie Liberté", "CB Boucherie Liberté")
    a_lui, autre_a_lui = importer(moussa, "Boucherie Liberté", "CB Boucherie Liberté")
    client_moussa = Client()
    client_moussa.force_login(moussa)
    corriger(client_moussa, a_lui, "LOISIR")
    avant = categories([a_lui, autre_a_lui])

    # awa corrige après moussa : la page ne propose que son opération à elle
    page = client_awa.get(corriger(client_awa, a_corriger, "FAMILLE").url)
    assert [t.id for t in page.context["operations"]] == [a_proposer.id]
    client_awa.post(page.request["PATH_INFO"], {"operations": [a_proposer.id, autre_a_lui.id]})
    assert categories([a_corriger, a_proposer]) == ["FAMILLE", "FAMILLE"]
    assert categories([a_lui, autre_a_lui]) == avant

    # La préférence de moussa tient toujours : chacun garde la sienne à l'import suivant
    assert Correction.objects.pour(moussa).get().retenue
    suites = [importer(u, "PAIEMENT MARCHAND BOUCHERIE LIBERTE", lot="B") for u in (awa, moussa)]
    assert [categories(s) for s in suites] == [["FAMILLE"], ["LOISIR"]]


def test_un_simple_lien_ne_corrige_pas_et_un_visiteur_est_redirige(client_awa, awa):
    t = creer_transaction(awa)
    assert client_awa.get(f"/transactions/{t.id}/corriger/").status_code == 405
    client_awa.logout()
    assert corriger(client_awa, t, "SANTE").url.startswith("/connexion/")
    assert client_awa.get("/corrections/").url.startswith("/connexion/")
    assert categories([t]) == ["ALIM"]


# --- Performance


def test_1000_lignes_avec_100_corrections_en_moins_de_10_secondes(client_awa, awa):
    # Le pire cas : aucun petit numéro, donc chaque nom est comparé aux 100 corrections
    lettres = "abcdefghijklmnopqrstuvwxyz"
    for i in range(100):
        nom = f"Restaurant {lettres[i % 26]}{lettres[i // 26]}mata Keur-Massar"
        t = creer_transaction(awa, f"p{i}", libelle=nom)
        Correction.objects.create(utilisateur=awa, transaction=t, libelle_normalise=nom.lower(),
                                  categorie_initiale_id="ALIM", categorie_corrigee_id="LOISIR")
    contenu = releve_wave(1000).decode()
    for i in range(1000):
        nom = f"Resto {lettres[i % 26]}{lettres[i // 26 % 26]}{lettres[i // 676]}ssa Grand-Yoff"
        contenu = contenu.replace(f"Boutique Numéro {i},", f"{nom},")
    debut = time.perf_counter()
    envoyer(client_awa, ("w.csv", contenu.encode()))
    duree = time.perf_counter() - debut
    print(f"1 000 lignes, 100 corrections : {duree:.2f} s")
    assert Transaction.objects.pour(awa).filter(import_releve__isnull=False).count() == 1000
    assert duree < 10
