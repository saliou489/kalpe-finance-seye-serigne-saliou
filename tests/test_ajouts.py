"""Ajouts de C13 (D-31) : reste d'un plafond, recherche, graphique, export et « Annuler », avec le cloisonnement."""

import csv
import io
import re
from datetime import date, datetime, timezone

import pandas as pd
import pytest

from depenses.models import Correction
from depenses.plafonds import enregistrer, reste
from depenses.tableau import colonnes_du_graphique, fetes_par_mois
from ml import config
from ml.libelles import normaliser_libelle
from test_application import creer_transaction
from test_corrections import categories, corriger, importer
from test_plafonds import texte, trois_mois
from test_previsions_application import depenser, effets  # noqa: F401 (effets : prévision calculable à la main)

pytestmark = pytest.mark.django_db

CALENDRIER = config.DONNEES / "calendrier_evenements.csv"


def operation(utilisateur, libelle, **champs):
    """Opération avec son libellé normalisé, comme après un import."""
    return creer_transaction(utilisateur, champs.pop("cle", libelle), libelle=libelle,
                             libelle_normalise=normaliser_libelle(libelle), **champs)


def libelles(reponse):
    return [t.libelle for t in reponse.context["page"]]


# --- « Il vous reste »


@pytest.mark.parametrize("plafond, en_lettres", [
    (10001, "Il vous reste 1 F"),
    (10000, "Il vous reste 0 F"),  # au plafond exact, rien n'est dépassé
    (9999, '<span class="etat depasse">Dépassé</span> de 1 F'),
    (60000, "Il vous reste 50 000 F"),
])
def test_reste_du_plafond_sur_le_tableau_et_sur_les_plafonds(client_awa, awa, plafond, en_lettres):
    trois_mois(awa)  # 10 000 par mois : 30 000 sur 3 mois ne doivent pas compter
    enregistrer(awa, {"ALIM": plafond})
    assert reste(plafond, 10000) == plafond - 10000
    for adresse in ("/", "/?periode=3mois"):
        page = texte(client_awa.get(adresse))
        assert en_lettres in page and page.count('<p class="reste">') == 1
    assert f"{en_lettres} en juin 2026" in texte(client_awa.get("/plafonds/"))


def test_reste_sur_le_mois_des_alertes(client_awa, awa):
    depenser(awa, "2026-05", 4000)
    depenser(awa, "2026-06", 9000)
    enregistrer(awa, {"ALIM": 10000})
    mai = {"periode": "dates", "du": "2026-05-01", "au": "2026-05-31"}
    assert "Il vous reste 6 000 F" in texte(client_awa.get("/", mai))
    assert "Il vous reste 1 000 F" in texte(client_awa.get("/"))


def test_reste_absent_sans_plafond_ou_sans_releve_et_cloisonne(client_awa, awa, moussa):
    enregistrer(awa, {"ALIM": 10000})
    depenser(moussa, "2026-06", 7000)
    assert 'class="reste"' not in texte(client_awa.get("/plafonds/"))  # aucun relevé : aucun mois à montrer
    depenser(awa, "2026-06", 1000, "SANTE")
    page = texte(client_awa.get("/plafonds/"))
    assert "Il vous reste 10 000 F" in page and page.count('class="reste"') == 1  # la dépense de moussa ne compte pas


# --- Recherche


@pytest.mark.parametrize("recherche, trouves", [
    ("mermoz", ["CB MARCHÉ MERMOZ 4", "Marché Mermoz"]),
    ("MARCHE", ["CB MARCHÉ MERMOZ 4", "Marché Mermoz"]),
    ("  Mârché   mermoz ", ["CB MARCHÉ MERMOZ 4", "Marché Mermoz"]),
    ("mermoz 4", ["CB MARCHÉ MERMOZ 4"]),
    ("78*****34", ["Envoi 78*****34"]),  # la normalisation efface ce numéro : il se cherche dans le libellé
    ("envoi 78*****34", ["Envoi 78*****34"]),
    ("100%", ["Boutique 100% Wax"]),  # % et _ sont des lettres comme les autres, pas des jokers
    ("_", []),
    ("introuvable", []),
])
def test_recherche_sans_casse_ni_accents(client_awa, awa, recherche, trouves):
    for libelle in ("Marché Mermoz", "CB MARCHÉ MERMOZ 4", "Envoi 78*****34", "Envoi 77*****12", "Boutique 100% Wax"):
        operation(awa, libelle)
    reponse = client_awa.get("/transactions/", {"q": recherche})
    assert libelles(reponse) == trouves
    if not trouves:
        assert f"Aucune opération trouvée pour « {recherche} »." in texte(reponse)


def test_recherche_ajoutee_aux_filtres_et_gardee_entre_les_pages(client_awa, awa, settings):
    settings.TRANSACTIONS_PAR_PAGE = 2
    for i in range(3):
        operation(awa, "Marché Mermoz", cle=f"m{i}", score_confiance=0.5)
    operation(awa, "Marché Mermoz", cle="sante", categorie_id="SANTE", score_confiance=0.5)
    operation(awa, "Marché Mermoz", cle="mai", date_heure=datetime(2026, 5, 3, tzinfo=timezone.utc), score_confiance=0.5)
    operation(awa, "Marché Mermoz", cle="sure", score_confiance=0.9)
    operation(awa, "Boutique", score_confiance=0.5)
    filtres = {"q": "mermoz", "categorie": "ALIM", "du": "2026-06-01", "au": "2026-06-30", "a_verifier": "1"}
    reponse = client_awa.get("/transactions/", filtres)
    assert reponse.context["page"].paginator.count == 3
    page = reponse.content.decode()
    assert "« mermoz » · Alimentation · juin 2026" in texte(reponse) and 'name="q" value="mermoz"' in page
    # Une nouvelle recherche garde les autres filtres
    assert re.findall(r'type="hidden" name="(\w+)" value="([\w-]+)"', page.partition('role="search"')[2].partition("</form>")[0]) == [
        ("categorie", "ALIM"), ("du", "2026-06-01"), ("au", "2026-06-30"), ("a_verifier", "1")]
    suivante = re.search(r'href="([^"]+)">Suivante', page)[1].replace("&amp;", "&")
    deuxieme = client_awa.get(f"/transactions/{suivante}")
    assert libelles(deuxieme) == ["Marché Mermoz"] and deuxieme.context["page"].paginator.count == 3


@pytest.mark.parametrize("recherche", ["\0", "a\0b", "<script>alert(1)</script>", "x" * 5000, "'; DROP TABLE x; --", "   "])
def test_recherche_trafiquee_sans_erreur(client_awa, awa, recherche):
    operation(awa, "Boutique")
    reponse = client_awa.get("/transactions/", {"q": recherche})
    assert reponse.status_code == 200 and "<script>alert" not in reponse.content.decode()
    assert client_awa.get("/transactions/exporter/", {"q": recherche}).status_code == 200


def test_recherche_sans_operation_d_un_autre(client_awa, awa, moussa):
    operation(awa, "Pharmacie Awa")
    operation(moussa, "Pharmacie Moussa")
    assert libelles(client_awa.get("/transactions/", {"q": "pharmacie"})) == ["Pharmacie Awa"]
    assert libelles(client_awa.get("/transactions/", {"q": "moussa"})) == []


# --- Graphique des mois


def colonnes(montants, prevision=None, debut=(2026, 1)):
    evolution = [{"mois": date(debut[0], debut[1] + i, 1), "montant": m, "choisi": False} for i, m in enumerate(montants)]
    return colonnes_du_graphique(evolution, prevision)


def test_milliers_arrondis_vers_le_haut_a_la_moitie(client_awa, awa):
    assert [c["milliers"] for c in colonnes([168500, 192500, 307500, 168499])] == [169, 193, 308, 168]
    for mois, montant in (("2026-04", 168500), ("2026-05", 192500), ("2026-06", 307500)):
        depenser(awa, mois, montant)
    page = texte(client_awa.get("/"))
    assert [k for k in re.findall(r"(\d+) k<i", page)][:3] == ["169", "193", "308"]


def test_fete_sur_le_mois_ou_l_on_depense(client_awa, awa):
    fetes = fetes_par_mois()
    assert fetes[date(2026, 3, 1)] == "Korité" and fetes[date(2026, 5, 1)] == "Tabaski"
    assert fetes[date(2025, 5, 1)] == "Tabaski" and date(2025, 6, 1) not in fetes  # le 7 juin se prépare en mai
    assert fetes[date(2026, 7, 1)] == "Magal" and date(2026, 8, 1) not in fetes  # le 2 août se prépare en juillet
    for mois in ("2026-01", "2026-06"):
        depenser(awa, mois, 1000)
    reponse = client_awa.get("/")
    assert [c["fete"] for c in reponse.context["colonnes"]] == ["", "", "Korité", "", "Tabaski", "", ""]
    assert re.findall(r"<em>(.*?)</em>", reponse.content.decode()) == ["Korité", "Tabaski", "Prévu"]


@pytest.mark.skipif(not CALENDRIER.is_file(), reason="data/ absent : contrôle à lancer sur le PC")
def test_dates_des_fetes_egales_au_calendrier_fourni():
    calendrier = pd.read_csv(CALENDRIER, encoding="utf-8")
    fournies = calendrier[calendrier["evenement"].isin(config.FETES)]
    assert config.DATES_FETES == dict(zip(fournies["date"], fournies["evenement"]))


def test_mois_prevu_present_seulement_s_il_suit(client_awa, awa):
    trois_mois(awa)
    derniere = client_awa.get("/").context["colonnes"][-1]
    # 10 000 x 1,5 pour l'Alimentation, mais 10 000 x 1,25 au total
    prevision = client_awa.get("/api/previsions/").json()["total_prevu"]
    assert (derniere["mois"], derniere["prevu"], derniere["montant"]) == (date(2026, 7, 1), True, prevision)
    # Une période passée s'arrête en mai : juillet ne la suit pas
    mai = client_awa.get("/", {"periode": "dates", "du": "2026-05-01", "au": "2026-05-31"})
    assert mai.context["colonnes"][-1]["mois"] == date(2026, 5, 1)
    assert 'class="prevu"' in client_awa.get("/").content.decode() and 'class="prevu"' not in mai.content.decode()


def test_pas_de_mois_prevu_sans_prevision(client_awa, awa):
    depenser(awa, "2026-06", 1000)
    reponse = client_awa.get("/")
    assert [c["prevu"] for c in reponse.context["colonnes"]] == [False] and "Prévu</em>" not in reponse.content.decode()


def test_mois_prevu_le_plus_cher_donne_l_echelle():
    prevu = colonnes([1000, 2000], {"mois": date(2026, 3, 1), "total": 4000})
    assert [c["hauteur"] for c in prevu] == [25, 50, 100]
    assert [c["hauteur"] for c in colonnes([0, 0])] == [0, 0]


def test_graphique_au_nombre_maximal_de_mois(client_awa, awa):
    for mois in ("2024-01", "2026-04", "2026-05", "2026-06"):
        depenser(awa, mois, 1000)
    adresse = "/?periode=dates&du=2024-01-01&au=2026-06-30"
    assert len(client_awa.get(adresse).context["colonnes"]) == config.MOIS_EVOLUTION_MAX + 1
    # L'API garde la réponse d'avant : ni fête, ni mois prévu, ni reste
    api = client_awa.get("/api/tableau-de-bord/?periode=dates&du=2024-01-01&au=2026-06-30").json()
    assert len(api["evolution"]) == config.MOIS_EVOLUTION_MAX
    assert set(api["evolution"][0]) == {"mois", "montant", "longueur", "choisi"} and "reste" not in api["categories"][0]


# --- Export CSV


def lire_export(reponse):
    assert reponse.status_code == 200 and reponse["Content-Type"] == "text/csv; charset=utf-8"
    assert reponse.content.startswith(b"\xef\xbb\xbf") and "attachment" in reponse["Content-Disposition"]
    return list(csv.DictReader(io.StringIO(reponse.content.decode("utf-8-sig")), delimiter=";"))


def test_export_complet_d_une_operation(client_awa, awa):
    operation(awa, 'Marché ; "Mermoz"', cle="1", date_heure=datetime(2026, 6, 3, 14, 5, tzinfo=timezone.utc),
              montant_fcfa=12500, reference_origine="PP1", score_confiance=0.5)
    operation(awa, "Frais", cle="2", source="Banque", date_heure=datetime(2026, 6, 1, tzinfo=timezone.utc), categorie_id=None)
    mermoz, frais = lire_export(client_awa.get("/transactions/exporter/"))
    assert mermoz == {"Date": "03/06/2026", "Heure": "14:05", "Libellé": 'Marché ; "Mermoz"', "Catégorie": "Alimentation",
                      "Sens": "Débit", "Montant (FCFA)": "12500", "Source": "Wave", "Référence": "PP1",
                      "Confiance (%)": "50", "À vérifier": "Oui"}
    assert (frais["Heure"], frais["Catégorie"], frais["Confiance (%)"], frais["À vérifier"]) == ("", "Non classée", "", "")


def test_export_egal_a_la_liste_sur_toutes_ses_pages(client_awa, awa, settings):
    settings.TRANSACTIONS_PAR_PAGE = 2
    for i in range(5):
        operation(awa, f"Marché Mermoz {i}", score_confiance=0.5)
    operation(awa, "Marché Sûr", score_confiance=0.9)
    operation(awa, "Marché Santé", categorie_id="SANTE", score_confiance=0.5)
    operation(awa, "Boutique", score_confiance=0.5)
    page = client_awa.get("/transactions/?q=marche&categorie=ALIM&du=2026-06-01&au=2026-06-30&a_verifier=1&page=2")
    lien = re.search(r'href="([^"]+)">Exporter en CSV', page.content.decode())[1].replace("&amp;", "&")
    assert "page=" not in lien
    lignes = lire_export(client_awa.get(lien))
    assert [ligne["Libellé"] for ligne in lignes] == [f"Marché Mermoz {i}" for i in (4, 3, 2, 1, 0)]


@pytest.mark.parametrize("dangereux", ["=1+1", "+221 77", "-5", "@SOMME(A1)"])
def test_export_neutralise_les_formules(client_awa, awa, dangereux):
    operation(awa, dangereux, reference_origine=dangereux)
    [ligne] = lire_export(client_awa.get("/transactions/exporter/"))
    assert ligne["Libellé"] == ligne["Référence"] == f"'{dangereux}"


def test_export_sans_rien_d_un_autre_ni_pour_un_visiteur(client_awa, awa, moussa):
    operation(awa, "Pharmacie Awa")
    operation(moussa, "Pharmacie Moussa")
    assert [ligne["Libellé"] for ligne in lire_export(client_awa.get("/transactions/exporter/?q=pharmacie"))] == ["Pharmacie Awa"]
    client_awa.logout()
    assert client_awa.get("/transactions/exporter/").url.startswith("/connexion/")


# --- « Annuler » après « Oublier »


def oublier(client, correction):
    return client.post(f"/corrections/{correction.id}/oublier/", follow=True)


def annuler(client, correction):
    return client.post(f"/corrections/{correction.id}/annuler-oubli/", follow=True)


def test_annuler_remet_la_preference(client_awa, awa):
    [t] = importer(awa, "Boucherie Liberté")
    corriger(client_awa, t, "FAMILLE")
    c = Correction.objects.get()
    page = oublier(client_awa, c).content.decode()
    assert f'method="post" action="/corrections/{c.id}/annuler-oubli/"' in page and ">Annuler</button>" in page
    assert client_awa.get(f"/corrections/{c.id}/annuler-oubli/").status_code == 405  # un simple lien ne change rien
    for _ in range(2):  # toucher deux fois « Annuler » ne gêne pas
        assert "de nouveau retenu en Famille et cérémonies" in texte(annuler(client_awa, c))
    c.refresh_from_db()
    [suivante] = importer(awa, "CB Boucherie Liberté", lot="B")
    assert c.retenue and categories([suivante]) == ["FAMILLE"]
    assert "Annuler</button>" not in client_awa.get("/corrections/").content.decode()  # le message ne revient pas


@pytest.mark.parametrize("oubliee_aussi", [False, True])
def test_annuler_refuse_apres_une_correction_plus_recente(client_awa, awa, oubliee_aussi):
    premiere, seconde, autre = importer(awa, "Boucherie Liberté", "CB BOUCHERIE LIBERTE", "Pharmacie Keur")
    corriger(client_awa, premiere, "FAMILLE")
    ancienne = Correction.objects.get()
    oublier(client_awa, ancienne)
    corriger(client_awa, autre, "SANTE")  # un autre commerce ne gêne pas ; le même, si
    corriger(client_awa, seconde, "LOISIR")
    recente = Correction.objects.get(transaction=seconde)
    if oubliee_aussi:
        oublier(client_awa, recente)
    page = texte(annuler(client_awa, ancienne))
    assert "Erreur :</strong>" in page and "vous avez corrigé ce commerce plus récemment" in page
    ancienne.refresh_from_db()
    recente.refresh_from_db()
    assert (ancienne.retenue, recente.retenue) == (False, not oubliee_aussi)
    if oubliee_aussi:
        assert "de nouveau retenu" in texte(annuler(client_awa, recente))  # la plus récente, elle, peut revenir


def test_annuler_accepte_apres_un_autre_commerce(client_awa, awa):
    boucherie, pharmacie = importer(awa, "Boucherie Liberté", "Pharmacie Keur")
    corriger(client_awa, boucherie, "FAMILLE")
    c = Correction.objects.get()
    oublier(client_awa, c)
    corriger(client_awa, pharmacie, "SANTE")
    assert "de nouveau retenu" in texte(annuler(client_awa, c))


def test_annuler_ne_retient_pas_un_libelle_trop_pauvre(client_awa, awa):
    [envoi] = importer(awa, "Envoi")
    corriger(client_awa, envoi, "FAMILLE")
    c = Correction.objects.get()
    annuler(client_awa, c)
    c.refresh_from_db()
    assert not c.retenue


def test_annuler_impossible_pour_un_autre(client_awa, awa, moussa):
    t = operation(moussa, "Garage Moussa")
    c = Correction.objects.create(utilisateur=moussa, transaction=t, libelle_normalise="garage moussa",
                                  categorie_corrigee_id="LOISIR", retenue=False)
    assert annuler(client_awa, c).status_code == 404
    c.refresh_from_db()
    assert not c.retenue
    # Et la correction plus récente d'un autre ne bloque pas awa
    mienne = operation(awa, "Garage Moussa")
    corriger(client_awa, mienne, "SANTE")
    a_moi = Correction.objects.pour(awa).get()
    oublier(client_awa, a_moi)
    Correction.objects.create(utilisateur=moussa, transaction=t, libelle_normalise="garage moussa", categorie_corrigee_id="ALIM")
    assert "de nouveau retenu" in texte(annuler(client_awa, a_moi))
