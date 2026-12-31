"""Design commun (C13) : chaque page répond, sans rien charger d'Internet, avec son menu, ses icônes et ses fiches."""

import re
from datetime import datetime, timezone
from pathlib import Path

import pytest
from django.conf import settings
from django.template.loader import render_to_string

from depenses.models import Categorie, Correction
from ml import config
from test_application import creer_transaction
from test_import import envoyer
from test_plafonds import texte, trois_mois
from test_releves import EXEMPLE

pytestmark = pytest.mark.django_db

ADRESSES = ["/", "/?periode=3mois", "/?periode=dates&du=x", "/transactions/", "/transactions/?a_verifier=1", "/plafonds/",
            "/previsions/", "/corrections/", "/imports/", "/imports/nouveau/"]
# Une adresse extérieure commence par http:, https: ou //, dans un attribut comme dans une feuille de style
EXTERIEUR = re.compile(r"""(?:https?:)?//[\w.-]+\.\w+|url\(|@import""")


def sans_commentaires_js(source):
    return re.sub(r"^\s*//.*$|\s// .*$", "", source, flags=re.MULTILINE)


@pytest.fixture
def compte_rempli(client_awa, awa):
    """Un compte avec de tout : trois mois, une opération à vérifier, une correction et des lignes rejetées."""
    trois_mois(awa)
    doute = creer_transaction(awa, "doute", libelle="Garage Awa", score_confiance=0.5)
    client_awa.post(f"/transactions/{doute.id}/corriger/", {"categorie": "TRANSP"})
    envoyer(client_awa, ("exemple.csv", EXEMPLE.read_bytes()))
    import_id = client_awa.get("/imports/").context["page"][0].id
    return [*ADRESSES, f"/transactions/{doute.id}/", f"/corrections/{Correction.objects.get().id}/", f"/imports/{import_id}/"]


# --- Toutes les pages


def verifier_page(reponse, statut=200):
    page = reponse.content.decode()
    assert reponse.status_code == statut
    assert not EXTERIEUR.search(page), EXTERIEUR.search(page)
    assert page.count("<h1") == 1 and 'id="lune"' in page
    return page


def test_chaque_page_repond_sans_adresse_exterieure(client_awa, compte_rempli):
    for adresse in compte_rempli:
        page = verifier_page(client_awa.get(adresse))
        assert page.count('aria-current="page"') + page.count('aria-current="true"') >= 1, adresse
        assert 'action="/deconnexion/"' in page and "Importer un relevé" in page


def test_chaque_page_repond_avec_un_compte_vide(client_awa):
    for adresse in ADRESSES:
        verifier_page(client_awa.get(adresse))


def test_visiteur_et_pages_d_erreur(client, compte_rempli):
    client.logout()
    for adresse in compte_rempli:
        assert client.get(adresse).status_code == 302
    for adresse, nom in (("/connexion/", "Connexion"), ("/inscription/", "Inscription")):
        page = verifier_page(client.get(adresse))
        assert f'aria-current="page">{nom}</a>' in page and "Se déconnecter" not in page
    verifier_page(client.get("/nulle-part/"), 404)


def test_style_et_script_sans_adresse_exterieure():
    statiques = Path(settings.STATICFILES_DIRS[0])
    assert sorted(f.name for f in statiques.iterdir()) == ["app.js", "style.css"]
    assert not EXTERIEUR.search((statiques / "style.css").read_text(encoding="utf-8"))
    assert not EXTERIEUR.search(sans_commentaires_js((statiques / "app.js").read_text(encoding="utf-8")))


@pytest.mark.parametrize("adresse, actif", [
    ("/", 'href="/" aria-current="page">Tableau de bord'),
    ("/transactions/", 'href="/transactions/" aria-current="page">Transactions'),
    ("/plafonds/", 'href="/plafonds/" aria-current="page">Plafonds'),
    ("/imports/nouveau/", 'href="/imports/" aria-current="true">Imports'),  # une page de la partie Imports
])
def test_page_active_du_menu(client_awa, adresse, actif):
    menu = client_awa.get(adresse).content.decode().partition('<nav class="menu"')[2].partition("</nav>")[0]
    assert actif in menu and menu.count("aria-current") == 1


# --- Icônes et messages


def test_une_icone_et_une_couleur_par_categorie():
    icones = {code: render_to_string("depenses/_icone.html", {"code": code}).strip()
              for code in [*Categorie.objects.values_list("code", flat=True), None]}
    assert len(icones) == 16  # les 15 catégories, et « Non classée »
    assert all(icone.count("<svg") == 1 and 'aria-hidden="true"' in icone for icone in icones.values())
    couleurs = [re.search(r"--c: (#\w{6})", icone)[1] for icone in icones.values()]
    dessins = [icone.partition("<svg")[2] for icone in icones.values()]
    assert len(set(couleurs)) == len(set(dessins)) == 16


@pytest.mark.parametrize("envoi, mot", [({"categorie": "SANTE"}, "Succès"), ({"categorie": "INCONNUE"}, "Erreur")])
def test_message_avec_une_icone_et_un_mot(client_awa, awa, envoi, mot):
    t = creer_transaction(awa)
    page = texte(client_awa.post(f"/transactions/{t.id}/corriger/", envoi, follow=True))
    [avis] = re.findall(r'<p class="avis.*?</p>', page)
    assert "<svg" in avis and f"{mot} :</strong>" in avis


# --- Tableau de bord


def test_categories_repliees_mais_presentes(client_awa, awa):
    codes = ["ALIM", "RESTO", "TRANSP", "LOGEM", "FACTURE", "TELECOM", "SANTE"]
    for rang, code in enumerate(codes):
        creer_transaction(awa, code, categorie_id=code, montant_fcfa=9000 - rang)
    page = texte(client_awa.get("/"))
    visibles, _, repliees = page.partition("<summary>Voir les 2 autres catégories</summary>")
    liens = [f"?categorie={code}&amp;" for code in codes]
    assert [lien for lien in liens if lien in visibles] == liens[:config.CATEGORIES_VISIBLES]
    assert [lien for lien in liens if lien in repliees] == liens[config.CATEGORIES_VISIBLES:]


def test_dernieres_operations_de_la_periode_et_de_l_utilisateur(client_awa, awa, moussa):
    for jour in range(1, 8):
        creer_transaction(awa, f"juin{jour}", date_heure=datetime(2026, 6, jour, tzinfo=timezone.utc))
    creer_transaction(awa, "mai", date_heure=datetime(2026, 5, 1, tzinfo=timezone.utc))
    creer_transaction(moussa, "secret", date_heure=datetime(2026, 6, 30, tzinfo=timezone.utc))
    assert [t.cle_doublon for t in client_awa.get("/").context["dernieres_operations"]] == [
        f"juin{jour}" for jour in (7, 6, 5, 4, 3)]
    mai = client_awa.get("/", {"periode": "dates", "du": "2026-05-01", "au": "2026-05-31"})
    assert [t.cle_doublon for t in mai.context["dernieres_operations"]] == ["mai"]
    assert "Boutique secret" not in texte(client_awa.get("/"))


def test_choix_des_dates_ouvert_sans_javascript(client_awa, awa):
    creer_transaction(awa)
    lien = "?periode=dates&amp;du=2026-06-01&amp;au=2026-06-30"
    page = client_awa.get("/").content.decode()
    assert lien in page and 'type="date"' not in page
    page = client_awa.get("/" + lien.replace("&amp;", "&")).content.decode()
    assert 'name="du" value="2026-06-01"' in page and 'name="au" value="2026-06-30"' in page


# --- Transactions et prévision


def test_operations_regroupees_par_jour(client_awa, awa):
    for cle, jour, heure in (("a", 3, 9), ("b", 3, 23), ("c", 4, 0)):
        creer_transaction(awa, cle, date_heure=datetime(2026, 6, jour, heure, tzinfo=timezone.utc))
    page = client_awa.get("/transactions/").content.decode()
    assert re.findall(r'<h2 class="jour">(.*?)</h2>|>(Boutique \w)</a>', page) == [
        ("4 juin 2026", ""), ("", "Boutique c"), ("3 juin 2026", ""), ("", "Boutique b"), ("", "Boutique a")]


def test_c_est_bon_seulement_si_le_modele_hesite_et_confirme(client_awa, awa):
    creer_transaction(awa, "sure", score_confiance=0.95, origine_categorie="modele")
    assert "C'est bon" not in client_awa.get("/transactions/").content.decode()
    doute = creer_transaction(awa, "doute", categorie_id="SANTE", score_confiance=0.4, origine_categorie="modele")
    page = client_awa.get("/transactions/").content.decode()
    assert page.count("C'est bon") == 1
    envoi = page[:page.index("C'est bon")].rpartition("<form")[2]
    assert f'action="/transactions/{doute.id}/corriger/"' in envoi and 'name="categorie" value="SANTE"' in envoi
    client_awa.post(f"/transactions/{doute.id}/corriger/", {"categorie": "SANTE", "suite": "/transactions/"})
    doute.refresh_from_db()
    assert (doute.categorie_id, doute.a_verifier) == ("SANTE", False)


def test_barres_de_la_prevision_a_la_meme_echelle(client_awa, awa, monkeypatch):
    budget = {"mois_manquants": 0, "categories": [
        {"code": "ALIM", "libelle": "Alimentation", "dernier": 10000, "prevu": 20000},
        {"code": "SANTE", "libelle": "Santé", "dernier": 5000, "prevu": 0}]}
    monkeypatch.setattr("depenses.views.prevoir_budget_de", lambda utilisateur: budget)
    page = client_awa.get("/previsions/").content.decode()
    assert re.findall(r'<i class="(\w+)" style="width: (\d+)%">', page) == [
        ("depense", "50"), ("prevu", "100"), ("depense", "25"), ("prevu", "0")]
