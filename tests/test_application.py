"""Comptes (EF1), cloisonnement (EF2) et contraintes de la base, sur une base PostgreSQL jetable."""

import importlib
from datetime import datetime, timezone

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction
from django.db.models import ProtectedError
from django.test import Client

from depenses.models import Categorie, Correction, Plafond, Transaction
from kalpe import settings as reglages

pytestmark = pytest.mark.django_db

MOT_DE_PASSE = "essai-Kalpe-2026"


def creer_transaction(utilisateur, cle="c1", **champs):
    """Une transaction saine, avec seulement les champs indiqués changés."""
    base = {"source": "Wave", "date_heure": datetime(2026, 6, 1, 12, tzinfo=timezone.utc), "libelle": f"Boutique {cle}",
            "libelle_normalise": "boutique", "montant_fcfa": 1000, "sens": "debit", "categorie_id": "ALIM"}
    return Transaction.objects.create(utilisateur=utilisateur, cle_doublon=cle, **(base | champs))


def refuse_par_la_base(nom_contrainte):
    """Vérifie que PostgreSQL refuse, et pour la raison attendue."""
    return pytest.raises(IntegrityError, match=nom_contrainte)


# --- Comptes (EF1)


def test_inscription_connecte_et_hache_le_mot_de_passe(client):
    reponse = client.post("/inscription/", {"username": "fatou", "password1": MOT_DE_PASSE, "password2": MOT_DE_PASSE})
    assert reponse.url == "/"  # le tableau de bord (D-29)
    assert client.get("/").status_code == 200
    with connection.cursor() as curseur:  # lecture directe : ce qui est vraiment écrit en base
        curseur.execute("SELECT password FROM comptes_utilisateur WHERE username = %s", ["fatou"])
        en_base = curseur.fetchone()[0]
    assert en_base.startswith("pbkdf2_sha256$") and MOT_DE_PASSE not in en_base


def test_inscription_refuse_un_mot_de_passe_trop_simple(client):
    reponse = client.post("/inscription/", {"username": "fatou", "password1": "12345678", "password2": "12345678"})
    assert "trop courant" in reponse.content.decode()
    assert not get_user_model().objects.exists()


def test_connexion_puis_deconnexion(client):
    get_user_model().objects.create_user("awa", password=MOT_DE_PASSE)
    refus = client.post("/connexion/", {"username": "awa", "password": "faux"})
    assert refus.status_code == 200 and "Saisissez un" in refus.content.decode()
    assert client.post("/connexion/", {"username": "awa", "password": MOT_DE_PASSE}).url == "/"
    assert client.get("/transactions/").status_code == 200
    assert client.get("/deconnexion/").status_code == 405  # un simple lien ne doit pas déconnecter
    client.post("/deconnexion/")
    assert client.get("/transactions/").status_code == 302


@pytest.mark.parametrize("adresse", ["/", "/plafonds/", "/transactions/", "/transactions/1/"])
def test_page_privee_redirige_le_visiteur(client, adresse):
    reponse = client.get(adresse)
    assert reponse.status_code == 302 and reponse.url == f"/connexion/?next={adresse}"


@pytest.mark.parametrize("adresse", ["/api/tableau-de-bord/", "/api/transactions/", "/api/transactions/1/"])
def test_api_repond_401_au_visiteur(client, adresse):
    reponse = client.get(adresse)
    assert reponse.status_code == 401 and "erreur" in reponse.json()


# --- Cloisonnement (EF2)


@pytest.mark.parametrize("prefixe", ["", "/api"])
def test_transaction_d_un_autre_introuvable(client_awa, awa, moussa, prefixe):
    a_moi, a_lui = creer_transaction(awa), creer_transaction(moussa)
    assert client_awa.get(f"{prefixe}/transactions/{a_moi.id}/").status_code == 200
    interdite = client_awa.get(f"{prefixe}/transactions/{a_lui.id}/")
    inexistante = client_awa.get(f"{prefixe}/transactions/{a_lui.id + 1000}/")
    assert interdite.status_code == inexistante.status_code == 404
    # Même réponse : rien ne révèle que la transaction existe chez quelqu'un d'autre
    assert interdite.headers["Content-Type"] == inexistante.headers["Content-Type"]
    if prefixe:
        assert interdite.json() == inexistante.json()


def test_listes_sans_aucune_ligne_d_un_autre(client_awa, awa, moussa):
    creer_transaction(awa, libelle="Boulangerie Awa")
    creer_transaction(moussa, libelle="Garage Moussa")
    page = client_awa.get("/transactions/").content.decode()
    assert "Boulangerie Awa" in page and "Garage Moussa" not in page
    api = client_awa.get("/api/transactions/").json()
    assert api["total"] == 1 and [t["libelle"] for t in api["transactions"]] == ["Boulangerie Awa"]


def test_liste_paginee(client_awa, awa, settings):
    settings.TRANSACTIONS_PAR_PAGE = 2
    ids = {creer_transaction(awa, cle=f"c{i}").id for i in range(5)}  # toutes à la même date
    pages = [client_awa.get(f"/api/transactions/?page={n}").json() for n in (1, 2, 3)]
    assert pages[0]["pages"] == 3
    vus = [t["id"] for page in pages for t in page["transactions"]]
    assert len(vus) == 5 and set(vus) == ids


# --- Contraintes posées dans la base


def test_les_15_categories_sont_chargees():
    types = list(Categorie.objects.values_list("type", flat=True))
    assert (len(types), types.count("depense"), types.count("neutre"), types.count("revenu")) == (15, 12, 2, 1)


def test_doublon_refuse_pour_un_meme_utilisateur_et_une_meme_source(awa, moussa):
    creer_transaction(awa, cle="WV1")
    creer_transaction(moussa, cle="WV1")  # même clé chez un autre utilisateur : permis
    creer_transaction(awa, cle="WV1", source="Banque")  # même clé, autre source : permis
    with refuse_par_la_base("transaction_sans_doublon"), transaction.atomic():
        creer_transaction(awa, cle="WV1")


def test_un_seul_plafond_par_categorie(awa):
    Plafond.objects.create(utilisateur=awa, categorie_id="ALIM", plafond_mensuel_fcfa=50000)
    with refuse_par_la_base("plafond_unique_par_categorie"), transaction.atomic():
        Plafond.objects.create(utilisateur=awa, categorie_id="ALIM", plafond_mensuel_fcfa=60000)


def test_nom_d_utilisateur_unique(awa):
    with refuse_par_la_base("username"), transaction.atomic():
        get_user_model().objects.create_user("awa")


@pytest.mark.parametrize("champs, contrainte", [
    ({"montant_fcfa": 0}, "transaction_montant_positif"),
    ({"score_confiance": 1.5}, "transaction_score_entre_0_et_1"),
    ({"score_confiance": -0.1}, "transaction_score_entre_0_et_1"),
    ({"source": "Inconnue"}, "transaction_source_connue"),
    ({"sens": "autre"}, "transaction_sens_connu"),
    ({"origine_categorie": "hasard"}, "transaction_origine_connue"),
])
def test_valeur_impossible_refusee(awa, champs, contrainte):
    with refuse_par_la_base(contrainte), transaction.atomic():
        creer_transaction(awa, **champs)


def test_plafond_nul_refuse(awa):
    with refuse_par_la_base("plafond_positif"), transaction.atomic():
        Plafond.objects.create(utilisateur=awa, categorie_id="ALIM", plafond_mensuel_fcfa=0)


def test_categorie_utilisee_non_supprimable(awa):
    creer_transaction(awa)
    with pytest.raises(ProtectedError):
        Categorie.objects.get(code="ALIM").delete()


# --- Pages d'erreur


def test_jeton_csrf_absent_page_en_francais(awa):
    client = Client(enforce_csrf_checks=True)
    client.force_login(awa)
    reponse = client.post("/imports/nouveau/")
    page = reponse.content.decode()
    assert reponse.status_code == 403 and "Page expirée" in page and "CSRF" not in page


def test_erreur_interne_page_sans_detail_technique(client_awa, monkeypatch):
    def panne(*args, **kwargs):
        raise RuntimeError("detail secret")

    monkeypatch.setattr("depenses.views.mes_transactions", panne)
    client_awa.raise_request_exception = False  # voir la page, comme un navigateur
    reponse = client_awa.get("/transactions/")
    page = reponse.content.decode()
    assert reponse.status_code == 500 and "Un problème est survenu" in page
    assert "detail secret" not in page and "Connexion" not in page


# --- Démarrage


def test_demarrage_lance_deux_fois_sans_doublon(monkeypatch):
    monkeypatch.setenv("MOT_DE_PASSE_DEMO", MOT_DE_PASSE)
    bilans = []
    for _ in range(2):
        call_command("migrate", verbosity=0)
        call_command("creer_demo", verbosity=0)
        bilans.append([m.objects.count() for m in (get_user_model(), Categorie, Transaction, Plafond)])
    assert bilans[0] == bilans[1] == [2, 15, 165, 6]  # 160 opérations pour awa, 5 pour moussa


def test_demonstration_montre_chaque_alerte_et_la_correction_apprise(client, monkeypatch):
    monkeypatch.setenv("MOT_DE_PASSE_DEMO", MOT_DE_PASSE)
    call_command("creer_demo", verbosity=0)
    client.login(username="awa", password=MOT_DE_PASSE)
    t = client.get("/api/tableau-de-bord/").json()
    assert (t["mois_de_reference"], [a["etat"] for a in t["alertes"]]) == ("2026-06-01", ["depasse", "presque", "risque"])

    operations = Transaction.objects.filter(utilisateur__username="awa")
    # Classées par la voie normale : aucune catégorie posée à la main
    assert set(operations.values_list("origine_categorie", flat=True)) == {"modele"}
    assert set(operations.values_list("source", flat=True)) == {"Wave", "Orange Money", "Banque"}
    par_mois = [operations.filter(date_heure__month=m).count() for m in range(1, 7)]
    assert sum(par_mois) == 160 and all(20 <= n <= 30 for n in par_mois)

    # Parcours du README : l'achat de juin corrigé, l'alerte de l'alimentation disparaît
    presque = t["alertes"][1]
    assert (presque["code"], presque["depense"], presque["pourcent"]) == ("ALIM", 44500, 89)
    mars, mai, juin = operations.filter(libelle="Boutique Mode Sandaga").order_by("date_heure")
    page = client.post(f"/transactions/{juin.id}/corriger/", {"categorie": "HABILL"}, follow=True).content.decode()
    assert f'value="{mars.id}"' in page and f'value="{mai.id}"' in page and "Mettre en Habillement et beauté" in page
    # Avant même de répondre à la proposition, puis après l'avoir acceptée
    for _ in range(2):
        apres = client.get("/api/tableau-de-bord/").json()
        assert [(a["code"], a["etat"]) for a in apres["alertes"]] == [("RESTO", "depasse"), ("FACTURE", "risque")]
        [alimentation] = [c for c in apres["categories"] if c["code"] == "ALIM"]
        assert (alimentation["montant"], alimentation["pourcent_plafond"]) == (34500, 69)
        assert apres["total_depenses"] == t["total_depenses"]
        client.post(f"/corrections/{Correction.objects.get().id}/", {"operations": [mars.id, mai.id]})
    assert set(operations.filter(libelle="Boutique Mode Sandaga").values_list("categorie", flat=True)) == {"HABILL"}


def test_pas_de_compte_de_demonstration_sans_mot_de_passe(monkeypatch):
    monkeypatch.delenv("MOT_DE_PASSE_DEMO", raising=False)
    call_command("creer_demo", verbosity=0)
    assert not get_user_model().objects.exists()


def test_refus_de_demarrer_sans_secret_key(monkeypatch):
    monkeypatch.delenv("SECRET_KEY")
    with pytest.raises(ImproperlyConfigured, match="SECRET_KEY est absente"):
        importlib.reload(reglages)


# --- Migration des libellés (D-16)


def test_migration_recalcule_les_anciens_libelles(awa):
    # Comme avant D-16 : le petit numéro avait été retiré
    ancienne = creer_transaction(awa, "c1", libelle="Groupe Kane 3", libelle_normalise="groupe kane")
    juste = creer_transaction(awa, "c2", libelle="Envoi 78*****34", libelle_normalise="envoi")
    correction = Correction.objects.create(utilisateur=awa, transaction=ancienne, libelle_normalise="groupe kane",
                                           categorie_initiale_id="ALIM", categorie_corrigee_id="LOISIR")
    importlib.import_module("depenses.migrations.0004_libelles_normalises").recalculer(apps, None)
    for objet in (ancienne, juste, correction):
        objet.refresh_from_db()
    assert (ancienne.libelle_normalise, juste.libelle_normalise) == ("groupe kane 3", "envoi")
    assert correction.libelle_normalise == "groupe kane 3"
