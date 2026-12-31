"""Plafonds (D-28) et alertes (D-27) : propositions, saisie, seuils et cloisonnement."""

import pytest

from depenses.models import Plafond
from depenses.plafonds import calculer_alertes, enregistrer, plafonds_de, proposer
from test_previsions_application import CODES, depenser, effets  # noqa: F401 (effets : prévision calculable à la main)

pytestmark = pytest.mark.django_db


def texte(reponse):
    """Page sans espaces insécables ni retours à la ligne, pour y chercher une phrase."""
    return " ".join(reponse.content.decode().replace("\xa0", " ").replace("\u202f", " ").split())


def trois_mois(utilisateur, montant=10000, categorie="ALIM"):
    """Assez d'historique pour une prévision. ALIM : 10 000 x 1,5 = 15 000 en juillet."""
    for mois in ("2026-04", "2026-05", "2026-06"):
        depenser(utilisateur, mois, montant, categorie)


# --- Proposition


@pytest.mark.parametrize("prevu, propose", [
    (15000, 16500),  # 16 500 tout juste : rien à arrondir
    (15001, 17000),  # 16 501,1 : aux 500 supérieurs, même pour 1 F
    (100, 500),
    (0, None),
    (None, None),
])
def test_montant_propose(prevu, propose):
    assert proposer(prevu) == propose


def test_proposition_visible_mais_pas_enregistree(client_awa, awa):
    trois_mois(awa)
    page = texte(client_awa.get("/plafonds/"))
    assert "Proposé : <strong>16 500</strong> (prévu : 15 000)" in page and page.count("Proposé :") == 1
    reprise = texte(client_awa.post("/plafonds/", {"reprendre": "1", "SANTE": "7000"}))
    assert 'name="ALIM" value="16 500"' in reprise and "pas encore enregistrées" in reprise
    assert 'name="SANTE" value="7000"' in reprise  # sans proposition, la saisie en cours reste
    assert not Plafond.objects.exists()


# --- Saisie


def test_enregistrer_remplacer_et_retirer(client_awa, awa):
    saisie = dict.fromkeys(CODES, "")
    reponse = client_awa.post("/plafonds/", saisie | {"ALIM": "50 000", "SANTE": "7000 FCFA"})
    assert reponse.url == "/plafonds/" and plafonds_de(awa) == {"ALIM": 50000, "SANTE": 7000}
    client_awa.post("/plafonds/", saisie | {"ALIM": "60\u202f000"})  # l'espace que l'application écrit elle-même
    assert plafonds_de(awa) == {"ALIM": 60000}


@pytest.mark.parametrize("faux, motif", [
    ("0", "Montant nul"), ("-500", "Montant négatif"), ("beaucoup", "Montant illisible"), ("99999999999", "Montant trop grand"),
])
def test_montant_faux_message_sur_sa_ligne_et_saisie_gardee(client_awa, awa, faux, motif):
    enregistrer(awa, {"ALIM": 1000})
    page = texte(client_awa.post("/plafonds/", {"ALIM": "50000", "RESTO": faux}))
    ligne = page[page.index('id="RESTO"'):page.index('id="SANTE"')]
    assert motif in ligne and page.count('aria-invalid="true"') == 1
    assert 'name="ALIM" value="50000"' in page and f'name="RESTO" value="{faux}"' in page
    assert plafonds_de(awa) == {"ALIM": 1000}  # tout ou rien


def test_plafonds_d_un_autre_ni_vus_ni_changes(client_awa, awa, moussa):
    enregistrer(moussa, {"ALIM": 77000})
    assert "77 000" not in texte(client_awa.get("/plafonds/"))
    client_awa.post("/plafonds/", {"ALIM": "", "RESTO": "5000"})
    assert plafonds_de(moussa) == {"ALIM": 77000} and plafonds_de(awa) == {"RESTO": 5000}


# --- Alertes


def alertes(depense=0, prevu=0, plafond=1000, reference=True):
    return calculer_alertes({"ALIM": "Alimentation"}, {"ALIM": plafond}, {"ALIM": depense}, {"ALIM": prevu}, reference)


@pytest.mark.parametrize("depense, etat", [(790, None), (799, None), (800, "presque"), (1000, "presque"), (1001, "depasse"),
                                           (1010, "depasse")])
def test_seuils(depense, etat):
    assert [a["etat"] for a in alertes(depense)] == ([etat] if etat else [])


def test_montant_du_depassement():
    [a] = alertes(1010)
    assert (a["depassement"], a["pourcent"], a["risque"]) == (10, 101, False)


@pytest.mark.parametrize("depense, prevu, etat, risque", [
    (500, 1000, None, None),  # prévision égale au plafond : il tient
    (500, 1001, "risque", True),
    (900, 1001, "presque", True),  # une seule ligne, le risque à la suite
    (1200, 1001, "depasse", True),
])
def test_risque_le_mois_prochain(depense, prevu, etat, risque):
    assert [(a["etat"], a["risque"]) for a in alertes(depense, prevu)] == ([(etat, risque)] if etat else [])


def test_mois_passe_seuls_les_depassements_comptent():
    assert alertes(900, 2000, reference=False) == []
    [a] = alertes(1200, 2000, reference=False)
    assert (a["etat"], a["risque"], a["prevu"]) == ("depasse", False, None)


def test_la_plus_grave_d_abord():
    libelles = {c: c for c in CODES}
    plafonds = dict.fromkeys(["ALIM", "RESTO", "SANTE", "EDUC"], 1000)
    resultat = calculer_alertes(libelles, plafonds, {"ALIM": 900, "RESTO": 1100, "EDUC": 5000}, {"SANTE": 2000}, True)
    assert [a["code"] for a in resultat] == ["EDUC", "RESTO", "ALIM", "SANTE"]
