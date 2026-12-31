"""Calcul de la prévision (D-25, D-26), sans base ni Django : petits cas vérifiables à la main."""

import numpy as np
import pandas as pd
import pytest

from ml import config, prevision, prevoir

CSV_NOTE = config.PREDICTIONS / "budget_juillet_2026.csv"
MODELE_FOURNI = config.DONNEES / "modele_soumission_budget.csv"


def table(debut, **montants):
    """Table d'un utilisateur : une liste de montants par catégorie, un mois chacun à partir de `debut`."""
    lignes = pd.MultiIndex.from_product([["U1"], montants], names=["user_id", "categorie"])
    mois = pd.period_range(debut, periods=len(next(iter(montants.values()))), freq="M")
    return pd.DataFrame(list(montants.values()), index=lignes, columns=mois, dtype=float)


# --- Table et effets

def test_table_avec_les_zeros():
    depenses = pd.DataFrame({"user_id": "U1", "categorie": ["ALIM", "ALIM", "SANTE"], "montant_fcfa": [100, 50, 30],
                             "mois": pd.PeriodIndex(["2026-01", "2026-01", "2026-03"], freq="M")})
    lignes = pd.MultiIndex.from_product([["U1", "U2"], ["ALIM", "SANTE"]], names=["user_id", "categorie"])
    t = prevision.construire_table(depenses, lignes, pd.period_range("2026-01", "2026-03", freq="M"))
    assert t.to_numpy().tolist() == [[150, 0, 0], [0, 0, 30], [0, 0, 0], [0, 0, 0]]


def test_effet_d_un_mois():
    effets = prevision.effets_de_mois(table("2026-01", ALIM=[100, 200, 400], EDUC=[0, 0, 0]))
    assert effets.loc["ALIM"].tolist() == [0.5, 1, 2]  # mois médian : 200
    assert effets.loc["EDUC"].tolist() == [1, 1, 1]  # rien à mesurer, aucune division par zéro


def test_effets_moyens_du_meme_mois():
    effets = prevision.effets_de_mois(table("2024-07", ALIM=[200] + [100] * 11 + [400]))  # juillet 2024 et 2025
    annee = prevision.effets_moyens(effets)
    assert (annee.loc["ALIM", 7], annee.loc["ALIM", 8]) == (3, 1)  # (2 + 4) / 2


# --- Prévision

def test_mediane_et_effet_du_mois_a_la_main():
    t = table("2026-01", ALIM=[100, 300, 120])
    effets = pd.DataFrame([[1, 2, 1]], index=["ALIM"], columns=t.columns)
    # Sans les effets : 100, 150, 120. Médiane 120, puis 120 x 1,5
    assert prevision.prevoir(t, effets, pd.Series({"ALIM": 1.5})).tolist() == pytest.approx([180])


def test_methode_retenue_reprend_l_effet_de_l_an_dernier():
    t = table("2024-07", ALIM=[200] + [100] * 11)  # juillet 2024 a coûté le double
    assert prevision.prevoir_mois(t, pd.Period("2025-07", "M")).tolist() == pytest.approx([200])
    assert prevision.prevoir_mois(t.iloc[:, 1:], pd.Period("2025-07", "M")).tolist() == pytest.approx([100])  # jamais vu


@pytest.mark.parametrize("methode", prevision.METHODES.values(), ids=prevision.METHODES)
def test_le_futur_ne_change_rien(methode):
    hasard = np.random.default_rng(config.GRAINE)
    t = table("2024-07", ALIM=hasard.integers(1, 1000, 24), SANTE=hasard.integers(1, 1000, 24))
    mois = pd.Period("2026-01", "M")
    prevu = prevision.prevoir_mois(t, mois, methode)
    futur, passe = t.copy(), t.copy()
    futur.loc[:, futur.columns >= mois] *= 1000  # le mois à prévoir et les suivants
    passe.loc[:, passe.columns < mois] *= 2
    assert prevision.prevoir_mois(futur, mois, methode).equals(prevu)
    assert not prevision.prevoir_mois(passe, mois, methode).equals(prevu)  # le test voit bien un changement


def test_budget_depense_rare_dans_les_imprevus():
    mois = pd.period_range("2026-04", periods=3, freq="M")
    t = pd.DataFrame([[10000] * 3, [5000, 0, 0], [0, 6000, 7000]], columns=mois,
                     index=pd.Index(["ALIM", "SANTE", "EDUC"], name="categorie"), dtype=float)
    effets = pd.DataFrame(1.0, index=[*t.index, prevision.TOTAL], columns=range(1, 13))
    effets.loc["ALIM", 7], effets.loc[prevision.TOTAL, 7] = 1.1, 1.25
    par_categorie, imprevus, total = prevision.prevoir_budget(t, effets, mois[-1] + 1)
    # Totaux 15 000, 16 000, 17 000 : médiane 16 000, x 1,25
    assert par_categorie.to_dict() == {"ALIM": 11000, "SANTE": 0, "EDUC": 6000}
    assert (imprevus, total) == (3000, 20000)
    effets.loc["ALIM", 7] = 3  # la somme dépasse : elle devient le total
    assert prevision.prevoir_budget(t, effets, mois[-1] + 1)[1:] == (0, 36000)


def test_en_francs():
    assert prevision.en_francs(pd.Series([-5.0, 10.4, 10.6])).tolist() == [0, 10, 11]


def test_wape_et_biais():
    reel, prevu = pd.Series([100, 0, 300]), pd.Series([50, 50, 400])
    # Écarts : 200. On divise par le réel (400), pas par le prévu (500), qui donnerait 0,4
    assert (prevision.wape(reel, prevu), prevision.biais(reel, prevu)) == (0.5, 0.25)


# --- Préparation des dépenses (D-06, D-07)

def test_lignes_reclassees_puis_montant_corrige(monkeypatch):
    t = pd.DataFrame({"user_id": "U1", "type_operation": "paiement_marchand", "sens": "debit",
                      "libelle": ["Boutique"] * 6 + ["", "Resto"], "categorie": ["ALIM"] * 5 + ["", "", "RESTO"],
                      "montant_fcfa": [1000] * 5 + [100000, 700, 90000]})
    monkeypatch.setattr(prevoir.categorisation, "predire", lambda modele, x: (["ALIM"] * len(x), [0.9] * len(x)))
    propre = prevoir.corriger_reclassees(prevoir.classer_manquantes(t, None))
    assert propre["categorie"].tolist() == ["ALIM"] * 6 + ["", "RESTO"]  # sans libellé : à part
    assert propre["montant_fcfa"].tolist() == [1000] * 6 + [700, 90000]


# --- Fichiers produits

def test_format_de_budget_juillet_2026():
    assert CSV_NOTE.read_bytes().startswith(b"user_id,categorie,montant_prevu\n")
    p = pd.read_csv(CSV_NOTE, dtype=str, keep_default_na=False, encoding="utf-8")
    assert len(p) == 6240 and not p.duplicated(["user_id", "categorie"]).any()
    assert (p["user_id"].nunique(), p["categorie"].nunique()) == (520, 12)
    assert p["montant_prevu"].str.fullmatch(r"\d+").all()  # entier, ni vide ni négatif


@pytest.mark.skipif(not MODELE_FOURNI.is_file(), reason="data/ absent : contrôle à lancer sur le PC")
def test_memes_lignes_que_le_modele_de_soumission():
    cles = ["user_id", "categorie"]
    assert pd.read_csv(CSV_NOTE, encoding="utf-8")[cles].equals(pd.read_csv(MODELE_FOURNI, encoding="utf-8")[cles])


def test_effets_de_mois_versionnes():
    effets = pd.read_csv(config.EFFETS_MOIS, index_col="categorie", encoding="utf-8")
    codes = set(pd.read_csv(CSV_NOTE, encoding="utf-8")["categorie"])
    assert set(effets.index) == codes | {prevision.TOTAL} and len(effets) == 13
    assert effets.columns.tolist() == [str(m) for m in range(1, 13)] and (effets > 0).all(axis=None)
