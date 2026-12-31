"""Tableau de bord (EF8, D-29) : totaux calculés à la main, périodes, alertes affichées, cloisonnement et durée."""

import time
from datetime import date, datetime, timedelta, timezone

import pytest

from depenses.models import Transaction
from depenses.plafonds import enregistrer
from depenses.tableau import Periode, PeriodeFausse, lire_periode
from ml import config
from test_application import creer_transaction
from test_plafonds import texte, trois_mois
from test_previsions_application import depenser, effets  # noqa: F401 (effets : prévision calculable à la main)

pytestmark = pytest.mark.django_db

API = "/api/tableau-de-bord/"
JUIN = date(2026, 6, 1)


# --- Périodes


@pytest.mark.parametrize("parametres, debut, fin, en_lettres, avant", [
    ({}, "2026-06-01", "2026-06-30", "juin 2026", "mai 2026"),
    ({"periode": "3mois"}, "2026-04-01", "2026-06-30", "avril à juin 2026", "janvier à mars 2026"),
    ({"periode": "6mois"}, "2026-01-01", "2026-06-30", "janvier à juin 2026", "juillet à décembre 2025"),
    ({"periode": "dates", "du": "2026-03-10", "au": "2026-03-19"}, "2026-03-10", "2026-03-19",
     "du 10 mars 2026 au 19 mars 2026", "du 28 février 2026 au 9 mars 2026"),
    ({"periode": "dates", "du": "2025-12-01", "au": "2026-01-31"}, "2025-12-01", "2026-01-31",
     "décembre 2025 à janvier 2026", "octobre à novembre 2025"),
    ({"periode": "dates", "du": "2026-06-05", "au": "2026-06-05"}, "2026-06-05", "2026-06-05",
     "le 5 juin 2026", "le 4 juin 2026"),
])
def test_periode_et_periode_d_avant(parametres, debut, fin, en_lettres, avant):
    periode = lire_periode(parametres, JUIN)
    assert periode == Periode(date.fromisoformat(debut), date.fromisoformat(fin))
    assert (str(periode), str(periode.precedente())) == (en_lettres, avant)


@pytest.mark.parametrize("parametres, message", [
    ({"periode": "dates", "du": "2026-06-30", "au": "2026-06-01"}, "après la date de fin"),
    ({"periode": "dates", "du": "30/06/2026", "au": "2026-06-30"}, "Dates illisibles"),
    ({"periode": "dates", "du": "2026-02-30", "au": "2026-06-30"}, "Dates illisibles"),
    ({"periode": "dates", "du": "2026-06-01"}, "Dates illisibles"),
    ({"periode": "dates", "du": "0001-01-01", "au": "2026-06-30"}, "Dates impossibles"),
    ({"periode": "siecle"}, "Période inconnue"),
])
def test_dates_fausses_message_sans_erreur(client_awa, awa, parametres, message):
    with pytest.raises(PeriodeFausse, match=message):
        lire_periode(parametres, JUIN)
    depenser(awa, "2026-06", 1000)
    page = client_awa.get("/", parametres)
    assert page.status_code == 200 and message in texte(page) and "Tableau de bord : juin 2026" in texte(page)
    api = client_awa.get(API, parametres)
    assert api.status_code == 400 and message in api.json()["erreur"]


# --- Totaux


def test_totaux_calcules_a_la_main(client_awa, awa):
    depenser(awa, "2026-05", 8000)
    depenser(awa, "2026-06", 6000)
    depenser(awa, "2026-06", 1500)
    depenser(awa, "2026-06", 2500, "SANTE")
    depenser(awa, "2026-06", 50000, "EPARGNE")
    depenser(awa, "2026-06", 60000, "RETRAIT")
    depenser(awa, "2026-06", 70000, "REVENU", sens="credit")
    depenser(awa, "2026-06", 900, "RESTO", sens="credit")  # un remboursement n'est pas une dépense
    depenser(awa, "2026-06", 333, None)
    t = client_awa.get(API).json()
    assert (t["total_depenses"], t["revenus"], t["epargne"], t["retraits"]) == (10000, 70000, 50000, 60000)
    assert [(c["code"], c["montant"], c["part"]) for c in t["categories"]] == [("ALIM", 7500, 75), ("SANTE", 2500, 25)]
    c = t["comparaison"]
    assert (c["disponible"], c["depenses"], c["ecart"], c["ecart_pourcent"]) == (True, 8000, 2000, 25)
    assert [(m["mois"], m["montant"], m["choisi"]) for m in t["evolution"]] == [
        ("2026-05-01", 8000, False), ("2026-06-01", 10000, True)]
    assert t["non_classees"] == 1

    page = texte(client_awa.get("/"))
    assert "10 000 FCFA" in page and "2 000 de plus (+25 %) que la période d'avant (mai 2026 : 8 000)" in page
    assert "Non classée : 1" in page and "Hors dépenses" in page


def test_bornes_de_la_periode_comprises(client_awa, awa):
    instants = [(5, 31, 23), (6, 1, 0), (6, 30, 23), (7, 1, 0)]
    for i, (mois, jour, heure) in enumerate(instants):
        creer_transaction(awa, f"c{i}", montant_fcfa=10 ** i, date_heure=datetime(2026, mois, jour, heure, tzinfo=timezone.utc))
    t = client_awa.get(API, {"periode": "dates", "du": "2026-06-01", "au": "2026-06-30"}).json()
    assert t["total_depenses"] == 110


def test_mois_de_reference_dernier_mois_avec_une_operation(client_awa, awa):
    depenser(awa, "2026-05", 1000)
    depenser(awa, "2026-06", 70000, "REVENU", sens="credit")
    t = client_awa.get(API).json()
    assert (t["mois_de_reference"], t["total_depenses"], t["categories"]) == ("2026-06-01", 0, [])
    assert "Aucune dépense sur cette période" in texte(client_awa.get("/"))


def test_sans_donnees_avant_pas_de_pourcentage(client_awa, awa):
    for mois in ("2026-04", "2026-05", "2026-06"):
        depenser(awa, mois, 1000)
    # Janvier à mars manquent en entier ; de même pour février et mars, à cheval sur le début des relevés
    for parametres in ({"periode": "3mois"}, {"periode": "dates", "du": "2026-05-01", "au": "2026-06-30"}):
        assert client_awa.get(API, parametres).json()["comparaison"]["disponible"] is False
        page = texte(client_awa.get("/", parametres))
        assert "Pas de comparaison" in page and "vos relevés commencent en avril 2026" in page and "+100" not in page


def test_periode_apres_les_releves_rien_importe_et_alertes_du_dernier_mois(client_awa, awa):
    trois_mois(awa)
    enregistrer(awa, {"ALIM": 12000})
    juillet = {"periode": "dates", "du": "2026-07-01", "au": "2026-07-31"}
    t = client_awa.get(API, juillet).json()
    assert (t["total_depenses"], t["comparaison"]["disponible"], t["comparaison"]["rien_importe"]) == (0, False, True)
    page = texte(client_awa.get("/", juillet))
    assert "Rien n'a été importé pour cette période" in page and "de moins" not in page and "100 %" not in page
    # Les alertes restent celles de juin, le mois de référence : juillet, sans relevé, n'en aurait qu'une fausse idée
    assert (t["mois_des_alertes"], [a["etat"] for a in t["alertes"]]) == ("2026-06-01", ["presque"])
    # Une période qui commence avant la dernière opération se compare toujours
    juin_et_juillet = {"periode": "dates", "du": "2026-06-01", "au": "2026-07-31"}
    assert client_awa.get(API, juin_et_juillet).json()["comparaison"]["rien_importe"] is False


def test_periode_d_avant_connue_mais_sans_depense(client_awa, awa):
    depenser(awa, "2026-05", 70000, "REVENU", sens="credit")
    depenser(awa, "2026-06", 1000)
    c = client_awa.get(API).json()["comparaison"]
    assert (c["disponible"], c["ecart"], c["ecart_pourcent"]) == (True, 1000, None)  # diviser par 0 n'a pas de sens
    assert "1 000 de plus que la période d'avant (mai 2026 : 0)" in texte(client_awa.get("/"))


def test_evolution_limitee_et_mois_vides_a_zero(client_awa, awa):
    depenser(awa, "2020-01", 1000)
    depenser(awa, "2026-06", 1000)
    assert len(client_awa.get(API).json()["evolution"]) == config.MOIS_EVOLUTION_MIN
    longue = client_awa.get(API, {"periode": "dates", "du": "2000-01-01", "au": "2099-12-31"}).json()
    assert len(longue["evolution"]) == config.MOIS_EVOLUTION_MAX and longue["evolution"][0]["montant"] == 0


# --- Alertes sur la page


def test_alertes_page_et_api(client_awa, awa):
    trois_mois(awa)  # prévision de juillet : 15 000
    trois_mois(awa, 20000, "RESTO")
    enregistrer(awa, {"ALIM": 12000, "RESTO": 15000, "SANTE": 5000})
    t = client_awa.get(API).json()
    assert [(a["code"], a["etat"], a["depassement"], a["risque"], a["prevu"]) for a in t["alertes"]] == [
        ("RESTO", "depasse", 5000, True, 20000), ("ALIM", "presque", 0, True, 15000)]
    page = texte(client_awa.get("/"))
    assert "20 000 FCFA dépensés pour un plafond de 15 000, soit <strong>5 000 de trop</strong>" in page
    assert "10 000 FCFA dépensés, 83 % du plafond de 12 000" in page and "15 000 FCFA prévus en juillet 2026" in page
    assert "0 sur un plafond de 5 000" in page  # un plafond sans dépense se voit aussi


def test_alertes_sur_le_dernier_mois_de_la_periode(client_awa, awa):
    trois_mois(awa)
    enregistrer(awa, {"ALIM": 12000})
    trois = client_awa.get(API, {"periode": "3mois"}).json()
    # 30 000 sur trois mois, mais 10 000 par mois : le plafond n'est pas dépassé
    assert trois["total_depenses"] == 30000 and [a["etat"] for a in trois["alertes"]] == ["presque"]
    assert "les alertes portent sur juin 2026 en entier" in texte(client_awa.get("/", {"periode": "3mois"}))
    # Mai n'est pas le mois de référence : ni « presque atteint », ni risque pour le mois suivant
    mai = {"periode": "dates", "du": "2026-04-01", "au": "2026-05-10"}
    t = client_awa.get(API, mai).json()
    assert (t["mois_des_alertes"], t["alertes"]) == ("2026-05-01", [])
    enregistrer(awa, {"ALIM": 9000})
    [a] = client_awa.get(API, mai).json()["alertes"]
    assert (a["etat"], a["depassement"], a["risque"]) == ("depasse", 1000, False)  # tout mai, pas seulement jusqu'au 10


@pytest.mark.parametrize("nombre, lien", [
    (3, None),  # tout est déjà visible
    (4, "Voir l'autre alerte"),
    (6, "Voir les 3 autres alertes"),
])
def test_trois_alertes_visibles_les_autres_repliees(client_awa, awa, nombre, lien):
    codes = ["ALIM", "EDUC", "LOISIR", "RESTO", "SANTE", "TRANSP"][:nombre]
    for rang, code in enumerate(codes, 1):
        trois_mois(awa, 10000 + 1000 * rang, code)  # le dernier est le plus dépassé
    enregistrer(awa, dict.fromkeys(codes, 10000))
    attendu = [f"{1000 * rang:,} de trop".replace(",", " ") for rang in range(nombre, 0, -1)]
    page = texte(client_awa.get("/"))
    visibles, _, repliees = page.partition("<details")
    repliees = repliees.partition("</details>")[0]
    assert [m for m in attendu if m in visibles] == attendu[:3]
    assert [m for m in attendu if m in repliees] == attendu[3:]  # repliées, mais bien dans la page
    if lien:
        assert f"<summary>{lien}</summary>" in repliees
    assert len(client_awa.get(API).json()["alertes"]) == nombre  # l'API donne tout


# --- Liens, corrections, cloisonnement


def test_lien_vers_les_transactions_de_la_categorie_et_de_la_periode(client_awa, awa):
    depenser(awa, "2026-06", 1111)
    depenser(awa, "2026-05", 2222)
    depenser(awa, "2026-06", 3333, "SANTE")
    lien = "/transactions/?categorie=ALIM&amp;du=2026-06-01&amp;au=2026-06-30"
    assert lien in client_awa.get("/").content.decode()
    page = texte(client_awa.get(lien.replace("&amp;", "&")))
    assert "−1 111" in page and "2 222" not in page and "3 333" not in page
    assert "Filtre : <strong>Alimentation · juin 2026</strong>" in page and "Toutes (1)" in page


@pytest.mark.parametrize("filtre, message", [
    ("categorie=XXX", "Catégorie inconnue"), ("du=hier&au=2026-06-30", "Dates illisibles"), ("du=2026-06-30&au=2026-06-01", "après"),
])
def test_filtre_faux_ignore_et_signale(client_awa, awa, filtre, message):
    depenser(awa, "2026-06", 1111)
    page = texte(client_awa.get(f"/transactions/?{filtre}"))
    assert message in page and "−1 111" in page


def test_corriger_une_categorie_change_le_tableau_aussitot(client_awa, awa):
    t = depenser(awa, "2026-06", 1000)
    enregistrer(awa, {"ALIM": 900, "SANTE": 5000})
    assert [a["code"] for a in client_awa.get(API).json()["alertes"]] == ["ALIM"]
    client_awa.post(f"/transactions/{t.id}/corriger/", {"categorie": "SANTE"})
    apres = client_awa.get(API).json()
    assert {c["code"]: c["montant"] for c in apres["categories"]} == {"SANTE": 1000, "ALIM": 0}
    assert apres["alertes"] == []
    client_awa.post(f"/transactions/{t.id}/corriger/", {"categorie": "EPARGNE"})
    assert client_awa.get(API).json()["total_depenses"] == 0


def test_rien_d_un_autre_utilisateur(client_awa, awa, moussa):
    depenser(awa, "2026-06", 1000)
    for mois in ("2026-04", "2026-05", "2026-06", "2026-08"):
        depenser(moussa, mois, 777000)
    enregistrer(moussa, {"ALIM": 5000})
    t = client_awa.get(API).json()
    assert (t["mois_de_reference"], t["total_depenses"], t["alertes"], t["nb_plafonds"]) == ("2026-06-01", 1000, [], 0)
    assert "777" not in texte(client_awa.get("/", {"periode": "6mois"}))


def test_compte_vide_invite_a_importer(client_awa):
    page = texte(client_awa.get("/"))
    assert "Importer un premier relevé" in page and "Alertes" not in page
    assert client_awa.get(API).json() == {"mois_de_reference": None}
    assert client_awa.get("/", {"periode": "dates", "du": "x"}).status_code == 200


# --- Durée


def test_page_en_moins_de_2_secondes_avec_5000_operations(client_awa, awa):
    debut = datetime(2025, 7, 1, tzinfo=timezone.utc)
    codes = ["ALIM", "RESTO", "TRANSP", "SANTE", "EPARGNE"]
    Transaction.objects.bulk_create(
        Transaction(utilisateur=awa, source="Wave", cle_doublon=str(i), libelle="Boutique", libelle_normalise="boutique",
                    date_heure=debut + timedelta(hours=i * 8736 / 5000), montant_fcfa=1000 + i, sens="debit",
                    categorie_id=codes[i % 5]) for i in range(5000))
    enregistrer(awa, dict.fromkeys(codes[:4], 50000))
    depart = time.perf_counter()
    reponse = client_awa.get("/", {"periode": "6mois"})
    duree = time.perf_counter() - depart
    print(f"\nTableau de bord, 5 000 opérations : {duree:.2f} s")
    assert reponse.status_code == 200 and duree < 2
