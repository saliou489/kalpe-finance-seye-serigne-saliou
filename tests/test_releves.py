"""Lecteurs de relevés (EF3) et clés de doublon (D-13), sans base ni Django."""

import codecs
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from depenses.releves import FichierRefuse, LigneInvalide, cles_doublon, lire_montant, lire_releve

RACINE = Path(__file__).resolve().parent.parent
DONNEES = RACINE / "tests" / "donnees"
EXEMPLE = RACINE / "docs" / "fichiers_exemple" / "banque_avec_erreurs.csv"

WAVE = "Transaction ID,Timestamp,Description,Amount,Currency\n"
ORANGE = "Référence;Date;Opération;Libellé;Sens;Montant\n"
BANQUE = "RELEVE DE COMPTE;DEMO\nPériode;janvier\n\nDate opération;Libellé;Débit;Crédit\n"


def lire(nom):
    return lire_releve((DONNEES / nom).read_bytes())


# --- Un relevé sain par format


def test_wave_le_signe_donne_le_sens():
    releve = lire("wave_janvier_mars.csv")
    assert (releve.source, len(releve.operations), releve.rejets) == ("Wave", 4, [])
    salaire, _, loyer, boutique = releve.operations
    assert (salaire.reference, salaire.montant_fcfa, salaire.sens) == ("WV9000001", 210000, "credit")
    assert salaire.date_heure == datetime(2026, 1, 4, 9, 12, 30, tzinfo=timezone.utc)
    assert (loyer.montant_fcfa, loyer.sens) == (60000, "debit")
    assert boutique.libelle == "Boutique Ndar, Saint-Louis"  # la virgule entre guillemets ne coupe pas la ligne


def test_orange_money_accents_sens_et_type():
    releve = lire("orange_money.csv")
    assert (releve.source, len(releve.operations), releve.rejets) == ("Orange Money", 3, [])
    credit, recu, _ = releve.operations
    assert (credit.libelle, credit.type_operation) == ("Achat crédit téléphone", "achat_credit")
    assert (credit.montant_fcfa, credit.sens) == (1000, "debit")
    assert (recu.libelle, recu.sens) == ("Reçu de Aïssatou B.", "credit")
    assert credit.date_heure == datetime(2026, 2, 3, 10, 34, tzinfo=timezone.utc)  # 3 février, pas 2 mars


def test_banque_debit_et_credit_separes():
    releve = lire("banque.csv")
    assert (releve.source, len(releve.operations), releve.rejets) == ("Banque", 4, [])
    salaire, retrait = releve.operations[:2]
    assert (salaire.montant_fcfa, salaire.sens, salaire.reference) == (310000, "credit", "")
    assert (retrait.montant_fcfa, retrait.sens) == (20000, "debit")


# --- Montants


@pytest.mark.parametrize("texte, attendu", [
    ("-6000", -6000), ("50000", 50000), ("5 000 FCFA", 5000), ("500 FCFA", 500), ("22 500,00", 22500),
    ("1\u00a0250\u00a0000,00", 1250000), ("5\u202f000\u202fFCFA", 5000), ("5\u2009000", 5000), ("6000.00", 6000),
])
def test_montant_lu(texte, attendu):
    assert lire_montant(texte) == attendu


@pytest.mark.parametrize("texte, motif", [
    ("", "Montant illisible"), ("dix mille", "Montant illisible"), ("12 34", "Montant illisible"),
    ("1.500", "Montant illisible"), ("5 000 EUR", "Montant illisible"), ("--5", "Montant illisible"),
    ("0,00", "Montant nul"), ("-0", "Montant nul"), ("100,50", "Montant avec centimes"),
    ("2147483648", "Montant trop grand"), ("9" * 5000, "Montant trop grand"),
])
def test_montant_refuse(texte, motif):
    with pytest.raises(LigneInvalide, match=motif):
        lire_montant(texte)


# --- Lignes rejetées


def test_fichier_d_exemple_une_ligne_fausse_par_motif():
    releve = lire_releve(EXEMPLE.read_bytes())
    assert [o.libelle for o in releve.operations] == ["Virement salaire", "Frais de tenue de compte"]
    assert [(r.numero_ligne, r.motif) for r in releve.rejets] == [
        (6, "Date illisible"),
        (7, "Date impossible"),
        (8, "Libellé vide"),
        (9, "Montant illisible"),
        (10, "Montant nul"),
        (11, "Montant avec centimes"),
        (12, "Montant négatif"),
        (13, "Montant trop grand"),
        (14, "Débit et crédit remplis"),
        (15, "Débit et crédit vides"),
        (16, "Nombre de colonnes incorrect"),
        (17, "Date dans le futur"),
    ]
    assert releve.rejets[3].contenu == "15/01/2026;Boutique Keur Fatou;dix mille;"


@pytest.mark.parametrize("entete, ligne, encodage, motif", [
    (WAVE, "WV1,2026-01-04T09:12:30Z,Taxi,-500,EUR", "utf-8", "Devise autre que XOF"),
    (WAVE, "WV1,04/01/2026,Taxi,-500,XOF", "utf-8", "Date illisible"),
    (WAVE, ",2026-01-04T09:12:30Z,Taxi,-500,XOF", "utf-8", "Identifiant vide"),
    (WAVE, "W" * 51 + ",2026-01-04T09:12:30Z,Taxi,-500,XOF", "utf-8", "Identifiant trop long"),
    (WAVE, "WV1,2026-01-04T09:12:30Z,Café,-500,XOF", "cp1252", "Caractères illisibles"),
    (WAVE, "WV1,2026-01-04T09:12:30Z," + "x" * 200_000 + ",-500,XOF", "utf-8", "Ligne illisible"),
    (ORANGE, "OM1;03/02/2026 10:34;retrait;Agent;Sortie;500 FCFA", "cp1252", "Sens inconnu"),
    (ORANGE, "OM1;03/02/2026 10:34;retrait;Agent;Débit;-500 FCFA", "cp1252", "Montant négatif"),
    (ORANGE, "OM1;03/02/2026 10:34;" + "r" * 31 + ";Agent;Débit;500 FCFA", "cp1252", "Type d'opération trop long"),
    (BANQUE, "05/01/2026;" + "x" * 256 + ";500,00;", "utf-8", "Libellé trop long"),
])
def test_autres_motifs(entete, ligne, encodage, motif):
    # L'en-tête garde l'encodage de son format ; seule la ligne peut être abîmée
    contenu = entete.encode("cp1252" if entete == ORANGE else "utf-8") + ligne.encode(encodage)
    assert [r.motif for r in lire_releve(contenu).rejets] == [motif]


@pytest.mark.parametrize("jour, motifs", [("09", []), ("10", []), ("11", ["Date dans le futur"])])
@pytest.mark.parametrize("entete, ligne, encodage", [
    (WAVE, "WV1,2026-03-{}T23:59:59Z,Taxi,-500,XOF", "utf-8"),
    (ORANGE, "OM1;{}/03/2026 23:59;retrait;Agent;Débit;500 FCFA", "cp1252"),
    (BANQUE, "{}/03/2026;Taxi;500,00;", "utf-8"),
])
def test_date_future_rejetee_au_jour_pres(entete, ligne, encodage, jour, motifs):
    """Hier et aujourd'hui (même à 23 h 59) sont acceptés, demain est rejeté (D-15)."""
    contenu = (entete + ligne.format(jour)).encode(encodage)
    releve = lire_releve(contenu, aujourd_hui=date(2026, 3, 10))
    assert [r.motif for r in releve.rejets] == motifs
    assert len(releve.operations) == 1 - len(motifs)


def test_guillemet_oublie_ne_touche_pas_les_lignes_suivantes():
    lignes = '05/01/2026;"Chez Awa;1 000,00;\n06/01/2026;Taxi;500,00;\n'
    releve = lire_releve((BANQUE + lignes).encode())
    assert [r.numero_ligne for r in releve.rejets] == [5]
    assert [o.libelle for o in releve.operations] == ["Taxi"]


def test_fins_de_ligne_windows_et_lignes_blanches():
    texte = BANQUE + "\n05/01/2026;Taxi;500,00;\n\n"
    releve = lire_releve(codecs.BOM_UTF8 + texte.replace("\n", "\r\n").encode())
    assert (len(releve.operations), releve.rejets) == (1, [])


# --- Fichiers refusés


@pytest.mark.parametrize("contenu, message", [
    (b"", "vide"),
    (codecs.BOM_UTF8 + b" \r\n", "vide"),
    (WAVE.encode(), "aucune opération"),
    (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR", "fichier texte"),
    (WAVE.encode("utf-16"), "fichier texte"),
    (b"nom,age\nAwa,30\n", "Format non reconnu"),
    (ORANGE.encode("utf-8") + b"x", "Format non reconnu"),  # bonnes colonnes, mauvais encodage
])
def test_fichier_refuse(contenu, message):
    with pytest.raises(FichierRefuse, match=message):
        lire_releve(contenu)


# --- Clés de doublon (D-13)


def test_cle_banque_distingue_les_lignes_identiques_par_leur_rang():
    cles = cles_doublon(lire("banque.csv"))
    assert cles[1:3] == ["2026-01-12|debit|20000|1|RETRAIT DAB PLATEAU", "2026-01-12|debit|20000|2|RETRAIT DAB PLATEAU"]
    assert cles == cles_doublon(lire("banque.csv"))  # relire le même relevé redonne les mêmes clés


def test_cle_banque_ne_confond_pas_deux_numeros():
    lignes = "05/01/2026;Retrait agent 771;500,00;\n05/01/2026;Retrait agent 772;500,00;\n"
    cles = cles_doublon(lire_releve((BANQUE + lignes).encode()))
    assert len(set(cles)) == 2 and all("|1|" in cle for cle in cles)


def test_cle_wave_est_l_identifiant_du_releve():
    assert cles_doublon(lire("wave_mars_avril.csv")) == ["WV9000003", "WV9000004", "WV9000005"]
