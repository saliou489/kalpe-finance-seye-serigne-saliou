"""Reconnaissance d'un commerce et rejeu des corrections (D-20), sans base ni Django."""

import pandas as pd
import pytest

from ml import config, rejouer
from ml.preferences import Memoire, lire_commerce, ressemblance

CSV_NOTE = config.PREDICTIONS / "corrections_rejeu.csv"
FOURNI = config.DONNEES / "corrections_utilisateurs.csv"


def reconnu(corrige, suivant):
    return Memoire([(corrige, "FAMILLE")]).chercher(suivant) == "FAMILLE"


# --- Même commerce ou non

@pytest.mark.parametrize("suivant", [
    "Boucherie Liberté",
    "PAIEMENT MARCHAND BOUCHERIE LIBERTE",  # casse, accents, façon de payer
    "Paie. marc. boucherie liberté",  # façon de payer abrégée
    "Boucherie Lib.",  # nom abrégé
    "Bocuherie Liberté",  # fautes de frappe
    "CB Bouchrie Liberté",
    "Boucherie Liberté Keur-Massar",  # quartier ajouté
])
def test_variantes_du_meme_commerce(suivant):
    assert reconnu("Achat Boucherie Liberté", suivant) and reconnu(suivant, "Achat Boucherie Liberté")


@pytest.mark.parametrize("corrige, suivant", [
    ("Groupe Kane", "Groupe Kane 3"),  # D-16
    ("Groupe Kane 2", "Groupe Kane 3"),
    ("Boucherie Liberté", "Boulangerie Liberté"),
    ("Taxi", "Taxi Faye"),  # un seul mot se trouverait dans tous les taxis
    ("Taxi Faye", "Taxi"),
])
def test_commerces_differents(corrige, suivant):
    assert not reconnu(corrige, suivant)


@pytest.mark.parametrize("corrige, suivant, attendu", [
    ("Envoi 78*****34", "ENVOI 78*****34", True),
    ("Envoi 78*****34", "Envoi 77*****16", False),
    ("Envoi 78*****34", "Envoi", False),
    ("Envoi 78*****34", "Envoi 78*****34 loyer", False),  # autre motif, autre dépense
    ("Envoi", "Envoi", False),  # ne désigne personne
    ("Transfert à Awa S.", "TRANSFERT A AWA S.", True),
    ("Transfert à Awa S.", "Transfert à Awa D.", False),  # 94 % de ressemblance, mais une autre personne
    ("Transfert à Awa S.", "Transfert à Awa S. loyer", False),
    ("", "", False),
])
def test_un_envoi_corrige_ne_change_pas_les_autres(corrige, suivant, attendu):
    assert reconnu(corrige, suivant) is attendu


@pytest.mark.parametrize("libelle", ["", "Envoi", "PAIEMENT", "Achat crédit", "123456"])
def test_nom_trop_pauvre(libelle):
    assert lire_commerce(libelle) is None


def test_un_achat_corrige_ne_change_pas_un_revenu():  # D-23
    memoire = Memoire([("CB Ets Sarr", "FAMILLE", "debit")])
    assert memoire.chercher("ETS SARR", "debit") == "FAMILLE"
    assert memoire.chercher("VIR recu ETS SARR", "credit") is None
    memoire.retenir("VIR recu ETS SARR", "REVENU", "credit")  # chaque sens garde sa préférence
    assert (memoire.chercher("Ets Sarr", "debit"), memoire.chercher("VIR recu ETS SARR", "credit")) == ("FAMILLE", "REVENU")


def test_ressemblance_dans_les_deux_sens():
    assert ressemblance("tangana gueye", "tangana guyee") == ressemblance("tangana guyee", "tangana gueye") > 0.85
    assert ressemblance("abonnement tv niang", "abonnement tv niang keur-massar") == 1


def test_la_plus_ressemblante_puis_la_plus_recente():
    memoire = Memoire([("Chez Fatou", "ALIM"), ("Chez Fatoum", "RESTO")])
    assert memoire.chercher("CB Chez Fatou") == "ALIM"  # identique, même si l'autre est plus récente
    # Les deux sont contenues dans le libellé : à égalité, la plus récente
    assert Memoire([("Groupe Lo", "ALIM"), ("Lo Medina", "RESTO")]).chercher("Groupe Lo Medina") == "RESTO"
    assert Memoire([("Groupe Lo", "ALIM"), ("CB GROUPE LO", "RESTO")]).chercher("Groupe Lo") == "RESTO"


# --- Rejeu

def corrections(*lignes):
    """(utilisateur, libellé, initiale, corrigée), une par jour."""
    t = pd.DataFrame(lignes, columns=["user_id", "libelle", "categorie_initiale", "categorie_corrigee"])
    return t.assign(transaction_id=[f"T{i}" for i in range(len(t))],
                    date_correction=[f"2026-01-{i + 1:02d} 10:00:00" for i in range(len(t))])


HISTOIRE = corrections(
    ("U1", "Taxi Faye", "TRANSP", "FAMILLE"),
    ("U2", "CB Taxi Faye", "TRANSP", "LOISIR"),
    ("U1", "Achat TAXI FAYE", "TRANSP", "FAMILLE"),
    ("U1", "Taxi Sarr", "TRANSP", "FAMILLE"),
    ("U1", "Groupe Lo", "ALIM", "RESTO"),
    ("U1", "Taxi Fyae Yoff", "TRANSP", "FAMILLE"),
)


def test_rejeu_propose_la_correction_du_meme_utilisateur():
    rejeu = rejouer.rejouer(HISTOIRE)
    # U2 n'apprend rien de U1 ; « Taxi Sarr » n'est pas déduit de la catégorie initiale (D-20)
    assert rejeu["categorie_proposee"].tolist() == ["TRANSP", "TRANSP", "FAMILLE", "TRANSP", "ALIM", "FAMILLE"]
    assert rejeu["comptee"].tolist() == [False, False, True, True, False, True]
    assert rejouer.taux(rejeu) == pytest.approx(2 / 3)


def test_rejeu_suit_les_dates_et_garde_l_ordre_du_fichier():
    melange = HISTOIRE.iloc[::-1]
    rejeu = rejouer.rejouer(melange)
    assert rejeu["transaction_id"].tolist() == melange["transaction_id"].tolist()
    assert rejeu.sort_index()["categorie_proposee"].tolist() == rejouer.rejouer(HISTOIRE)["categorie_proposee"].tolist()


def test_le_rejeu_n_utilise_jamais_une_correction_posterieure():
    avant = rejouer.rejouer(HISTOIRE)["categorie_proposee"]
    for n in range(1, len(HISTOIRE)):
        futur = HISTOIRE.copy()
        futur.loc[n:, ["libelle", "categorie_corrigee"]] = ["Taxi Faye", "SANTE"]
        apres = rejouer.rejouer(futur)["categorie_proposee"]
        assert apres[:n].tolist() == avant[:n].tolist()


def test_operations_touchees_a_tort_avec_le_passe_seulement():
    operations = pd.DataFrame([("Taxi Faye", "TRANSP", "2026-01-01 09:00:00"),  # avant la correction
                               ("CB Taxi Faye", "TRANSP", "2026-01-01 11:00:00"),
                               ("Taxi Faye", "FAMILLE", "2026-01-01 12:00:00"),  # déjà juste
                               ("Taxi Sy", "TRANSP", "2026-01-01 13:00:00")],
                              columns=["libelle", "categorie", "date_heure"]).assign(sens="debit")
    revenu = pd.DataFrame([("VIR recu Taxi Faye", "REVENU", "2026-01-01 14:00:00", "credit")],
                          columns=["libelle", "categorie", "date_heure", "sens"])
    operations = pd.concat([operations, revenu], ignore_index=True)
    touchees = rejouer.chercher_touchees(HISTOIRE[:1], operations, config.SEUIL_COMMERCE)
    assert [(t["libelle"], t["donnee"], t["meme_depart"]) for t in touchees] == [("CB Taxi Faye", "FAMILLE", True)]


# --- Fichier noté

def test_format_de_corrections_rejeu():
    assert CSV_NOTE.read_bytes().startswith(b"transaction_id,categorie_proposee\n")
    p = pd.read_csv(CSV_NOTE, dtype=str, keep_default_na=False, encoding="utf-8")
    assert list(p.columns) == ["transaction_id", "categorie_proposee"]
    assert len(p) == 7023 and p["transaction_id"].is_unique
    codes = {"ALIM", "RESTO", "TRANSP", "LOGEM", "FACTURE", "TELECOM", "SANTE", "EDUC", "LOISIR", "HABILL", "FAMILLE",
             "FRAIS", "EPARGNE", "RETRAIT", "REVENU"}
    assert set(p["categorie_proposee"]) <= codes  # une valeur vide n'est pas un code


@pytest.mark.skipif(not FOURNI.is_file(), reason="data/ absent : contrôle à lancer sur le PC")
def test_le_fichier_note_est_celui_du_code_actuel():
    fournies = pd.read_csv(FOURNI, dtype=str, keep_default_na=False, encoding="utf-8")
    p = pd.read_csv(CSV_NOTE, dtype=str, keep_default_na=False, encoding="utf-8")
    rejeu = rejouer.rejouer(fournies)
    assert p["transaction_id"].tolist() == fournies["transaction_id"].tolist()
    assert p["categorie_proposee"].tolist() == rejeu["categorie_proposee"].tolist()
    assert rejeu["comptee"].sum() == 6638 and rejouer.taux(rejeu) >= 0.90  # tous les points du cahier
