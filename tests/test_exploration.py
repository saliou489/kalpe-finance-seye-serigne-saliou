"""Un test par fonction d'exploration, sur de petits tableaux écrits ici (jamais les vraies données)."""

import pandas as pd
import pytest

from ml import exploration

CATEGORIES = pd.DataFrame({"code": ["ALIM", "FAMILLE", "EPARGNE", "REVENU"],
                           "type": ["depense", "depense", "neutre", "revenu"]})


def transactions(*modifications):
    """Une dépense saine par dictionnaire reçu, avec seulement les champs indiqués changés."""
    base = {"user_id": "U1", "date_heure": "2025-03-10 12:00:00", "source": "Wave", "montant_fcfa": 1000,
            "sens": "debit", "categorie": "ALIM"}
    return exploration.ajouter_mois(pd.DataFrame([base | m for m in modifications]))


def par_mois(montants, **champs):
    """Une dépense par mois : {"2025-04": 100, ...}."""
    return [{"date_heure": f"{mois}-10 12:00:00", "montant_fcfa": m} | champs for mois, m in montants.items()]


def test_ajouter_mois():
    t = transactions({"date_heure": "2025-03-31 23:59:59"}, {"date_heure": "2025-04-01 00:00:00"})
    assert t["mois"].astype(str).tolist() == ["2025-03", "2025-04"]


def test_depenses_sans_epargne_ni_revenu_ni_categorie_vide():
    t = transactions({}, {"categorie": "EPARGNE"}, {"categorie": "REVENU", "sens": "credit"}, {"categorie": ""})
    assert exploration.selectionner_depenses(t, CATEGORIES).index.tolist() == [0]


def test_debits_sans_categorie():
    t = transactions({}, {"categorie": ""}, {"categorie": "", "sens": "credit"})
    assert exploration.debits_sans_categorie(t).index.tolist() == [1]


def test_constat_moyens():
    parts, moyens = exploration.constat_moyens(transactions(
        {"montant_fcfa": 3000}, {"source": "Banque"}, {"user_id": "U2", "montant_fcfa": 0}))
    assert parts.to_dict() == {"Wave": 0.75, "Banque": 0.25}
    assert moyens.to_dict() == {"U1": 2, "U2": 1}


@pytest.mark.parametrize("date, attendu", [("2025-06-07", "2025-05"), ("2026-05-27", "2026-05"),
                                           ("2025-01-02", "2024-12")])
def test_mois_de_preparation(date, attendu):
    assert str(exploration.mois_de_preparation(pd.Timestamp(date))) == attendu


def test_constat_fetes_compare_aux_mois_voisins():
    depenses = transactions(*par_mois({"2025-04": 100, "2025-05": 180, "2025-06": 140}))
    calendrier = pd.DataFrame({"date": ["2025-06-07", "2025-05-20", "2026-05-27"],
                               "evenement": ["Tabaski", "Rentrée scolaire", "Tabaski"]})
    fetes = exploration.constat_fetes(depenses, calendrier)
    # La rentrée n'est pas une fête ; la Tabaski 2026 est hors de la période
    assert fetes["mois"].astype(str).tolist() == ["2025-05"]
    assert fetes.loc[0, "hausse_avant"] == pytest.approx(0.8)
    assert fetes.loc[0, "hausse_voisins"] == pytest.approx(0.5)
    assert fetes.loc[0, "hausse_deux_mois"] == pytest.approx(0.6)


def test_hausse_par_categorie():
    depenses = transactions(*par_mois({"2025-04": 100, "2025-05": 110, "2025-06": 100}),
                            *par_mois({"2025-04": 100, "2025-05": 300, "2025-06": 200}, categorie="FAMILLE"))
    hausse = exploration.hausse_par_categorie(depenses, pd.Period("2025-05", "M"))
    assert hausse.index.tolist() == ["FAMILLE", "ALIM"]
    assert hausse.loc["FAMILLE", "hausse_fcfa"] == 150
    assert hausse.loc["FAMILLE", "hausse"] == pytest.approx(1.0)


def suivi_exemple():
    """Plafond de 1000 : dépassé en avril seulement (1000 pile en mars, rien en mai)."""
    depenses = transactions(*par_mois({"2025-03": 600}), *par_mois({"2025-03": 400, "2025-04": 2000}),
                            *par_mois({"2025-05": 9000}, categorie="FAMILLE"))
    budgets = pd.DataFrame({"user_id": ["U1"], "categorie": ["ALIM"], "plafond_mensuel_fcfa": [1000]})
    return exploration.suivre_plafonds(depenses, budgets)


def test_suivre_plafonds():
    suivi = suivi_exemple()
    assert suivi["montant_fcfa"].tolist() == [1000, 2000, 0]
    assert suivi["depasse"].tolist() == [False, True, False]


def test_constat_plafonds():
    suivi = pd.DataFrame({"user_id": ["U1"] * 4, "mois": ["03", "03", "04", "04"],
                          "categorie": ["ALIM", "SANTE"] * 2, "depasse": [True, True, False, True]})
    au_moins_un, taux = exploration.constat_plafonds(suivi)
    assert au_moins_un == 1
    assert taux.to_dict() == {"SANTE": 1, "ALIM": 0.5}


def test_plafond_sur_depense():
    assert exploration.plafond_sur_depense(suivi_exemple()).tolist() == [1.0]


def test_graphiques():
    pytest.importorskip("matplotlib", reason="outil de requirements-notebook.txt")
    depenses = transactions(*par_mois({"2025-04": 100, "2025-05": 180, "2025-06": 140}))
    fetes = exploration.constat_fetes(depenses, pd.DataFrame({"date": ["2025-06-07"], "evenement": ["Tabaski"]}))
    figures = [exploration.tracer_moyens(*exploration.constat_moyens(depenses)),
               exploration.tracer_fetes(depenses, fetes),
               exploration.tracer_plafonds(*exploration.constat_plafonds(suivi_exemple()))]
    for figure in figures:
        axe = figure.axes[0]
        assert axe.get_title(loc="left") and axe.get_xlabel() and axe.get_ylabel()
