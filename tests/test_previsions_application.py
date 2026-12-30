"""Prévision dans l'application (EF7) : page, API, correction prise en compte, cloisonnement."""

from datetime import datetime, timezone

import pandas as pd
import pytest

from depenses import previsions
from depenses.previsions import prevoir_budget_de
from ml.prevision import TOTAL
from test_application import creer_transaction

pytestmark = pytest.mark.django_db

CODES = ["ALIM", "RESTO", "TRANSP", "LOGEM", "FACTURE", "TELECOM", "SANTE", "EDUC", "LOISIR", "HABILL", "FAMILLE", "FRAIS"]


@pytest.fixture(autouse=True)
def effets(monkeypatch):
    """Effets choisis pour le calcul à la main : tous à 1, sauf ALIM (1,5) et le total (1,25) en juillet."""
    tableau = pd.DataFrame(1.0, index=[*CODES, TOTAL], columns=range(1, 13))
    tableau.loc["ALIM", 7], tableau.loc[TOTAL, 7] = 1.5, 1.25
    monkeypatch.setattr(previsions, "charger_effets", lambda: tableau)


def depenser(utilisateur, mois, montant, categorie="ALIM", **champs):
    annee, numero = map(int, mois.split("-"))
    cle = f"{mois}-{categorie}-{montant}"
    return creer_transaction(utilisateur, cle, date_heure=datetime(annee, numero, 15, tzinfo=timezone.utc),
                             montant_fcfa=montant, categorie_id=categorie, **champs)


def prevus(budget):
    return {c["code"]: c["prevu"] for c in budget["categories"]}


def test_page_et_api_donnent_le_meme_budget(client_awa, awa):
    for mois, rare in [("2026-04", "SANTE"), ("2026-05", "EDUC"), ("2026-06", "LOISIR")]:
        depenser(awa, mois, 10000)
        depenser(awa, mois, 15000, rare)
    b = client_awa.get("/api/previsions/").json()
    assert (b["mois_prevu"], b["dernier_mois"], b["mois_manquants"]) == ("2026-07-01", "2026-06-01", 0)
    # ALIM 10 000 x 1,5 ; les dépenses rares valent 0 ; total 25 000 x 1,25
    assert prevus(b) == {code: 0 for code in CODES} | {"ALIM": 15000}
    assert (b["imprevus"], b["total_prevu"], b["total_dernier"]) == (16250, 31250, 25000)

    page = " ".join(client_awa.get("/previsions/").content.decode().replace("\xa0", " ").replace("\u202f", " ").split())
    assert "Prévision pour juillet 2026" in page and "Dépensé en juin 2026" in page
    assert '<td class="nombre">10 000</td><td class="nombre">15 000</td>' in page
    assert '<td>Imprévus</td><td class="nombre"></td><td class="nombre">16 250</td>' in page
    assert '<td class="nombre">25 000</td><td class="nombre">31 250</td>' in page
    for limite in ("Dépenses rares", "Fêtes", "Historique court", "Relevés non importés"):
        assert limite in page and any(limite in x for x in b["limites"])


def test_epargne_retraits_revenus_et_non_classees_exclus(awa):
    for mois in ("2026-04", "2026-05", "2026-06"):
        depenser(awa, mois, 1000)
        depenser(awa, mois, 50000, "EPARGNE")
        depenser(awa, mois, 60000, "RETRAIT")
        depenser(awa, mois, 70000, "REVENU", sens="credit")
        depenser(awa, mois, 80000, None)
        depenser(awa, mois, 90000, "RESTO", sens="credit")  # un remboursement n'est pas une dépense
    b = prevoir_budget_de(awa)
    assert (b["total_prevu"], b["total_dernier"], len(b["categories"])) == (1500, 1000, 12)
    assert set(prevus(b)) == set(CODES)


def test_que_des_revenus_prevision_a_zero(awa):
    for mois in ("2026-04", "2026-06"):
        depenser(awa, mois, 70000, "REVENU", sens="credit")
    assert prevoir_budget_de(awa)["total_prevu"] == 0


@pytest.mark.parametrize("mois, manquants", [([], 3), (["2026-06"], 2), (["2026-05", "2026-06"], 1)])
def test_moins_de_3_mois_pas_de_prevision(client_awa, awa, mois, manquants):
    for m in mois:
        depenser(awa, m, 1000)
    page = client_awa.get("/previsions/").content.decode()
    assert f"il en manque {manquants}" in page and "Imprévus" not in page
    api = client_awa.get("/api/previsions/").json()
    assert api["mois_manquants"] == manquants and "total_prevu" not in api


def test_mois_vide_au_milieu_compte_comme_zero(awa):
    # Avril, mai (rien), juin : sans le zéro de mai, la médiane serait 2 000 et non 1 000
    depenser(awa, "2026-04", 1000)
    depenser(awa, "2026-06", 3000)
    b = prevoir_budget_de(awa)
    assert b["nb_mois"] == 3 and prevus(b)["ALIM"] == 1500


def test_de_decembre_a_janvier(client_awa, awa):
    for mois in ("2025-10", "2025-11", "2025-12"):
        depenser(awa, mois, 1000)
    assert client_awa.get("/api/previsions/").json()["mois_prevu"] == "2026-01-01"
    assert "Prévision pour janvier 2026" in client_awa.get("/previsions/").content.decode()


def test_correction_prise_en_compte_tout_de_suite(client_awa, awa):
    operations = [depenser(awa, mois, 1000) for mois in ("2026-04", "2026-05", "2026-06")]
    assert prevus(prevoir_budget_de(awa))["SANTE"] == 0
    for t in operations:
        client_awa.post(f"/transactions/{t.id}/corriger/", {"categorie": "SANTE"})
    b = prevus(client_awa.get("/api/previsions/").json())
    assert (b["ALIM"], b["SANTE"]) == (0, 1000)


def test_rien_d_un_autre_utilisateur(client_awa, awa, moussa):
    for mois in ("2026-04", "2026-05", "2026-06"):
        depenser(awa, mois, 1000)
        depenser(moussa, mois, 500000)
    depenser(moussa, "2026-08", 500000)  # ne décale pas non plus le mois prévu d'awa
    b = client_awa.get("/api/previsions/").json()
    assert (b["mois_prevu"], b["total_prevu"], b["total_dernier"]) == ("2026-07-01", 1500, 1000)


def test_visiteur_non_connecte(client):
    assert client.get("/previsions/").url == "/connexion/?next=/previsions/"
    assert client.get("/api/previsions/").status_code == 401
