"""Un test par contrôle de l'audit, sur de petits tableaux écrits ici (jamais les vraies données)."""

import pandas as pd
import pytest

from ml import audit, libelles

UTILISATEURS = pd.DataFrame({
    "user_id": ["U1", "U2"], "age": ["25", "30"], "logement": ["locataire", "hébergé"],
    "date_inscription": ["2024-01-01", "2025-01-01"], "revenu_mensuel_fcfa": ["200000", "300000"],
})


def transactions(*modifications):
    """Une ligne saine par dictionnaire reçu, avec seulement les champs indiqués changés."""
    lignes = []
    for i, modification in enumerate(modifications, start=1):
        ligne = {"transaction_id": f"T{i}", "user_id": "U1", "date_heure": "2025-03-10 12:00:00",
                 "source": "Wave", "type_operation": "paiement_marchand", "libelle": f"Boutique {i}",
                 "montant_fcfa": "1000", "sens": "debit", "categorie": "ALIM"}
        lignes.append(ligne | modification)
    return pd.DataFrame(lignes)


def ids(lignes):
    return lignes["transaction_id"].tolist()


# --- Outils

def test_lire_dates_met_le_jour_avant_le_mois():
    dates = audit.lire_dates(pd.Series(["2025-02-01 08:30:15", "01/02/2025 08:30", "hier"]))
    assert dates[0] == pd.Timestamp("2025-02-01 08:30:15")
    assert dates[1] == pd.Timestamp("2025-02-01 08:30")
    assert pd.isna(dates[2])


@pytest.mark.parametrize("libelle, attendu", [
    ("  CAFÉ  Liberté 8 ", "cafe liberte 8"),
    ("Groupe Kane 3", "groupe kane 3"),  # un autre commerce que « Groupe Kane » (D-16)
    ("Groupe Kane", "groupe kane"),
    ("Forfait mensuel 5Go", "forfait mensuel 5go"),
    ("Boutique 12", "boutique 12"),
    ("Compteur 704", "compteur"),
    ("Compteur 70624", "compteur"),
    ("Envoi 78*****34", "envoi"),
    ("envoi78*****34 loyer", "envoi loyer"),
    ("Achat crédit 70***.", "achat credit ."),
])
def test_normaliser_libelle(libelle, attendu):
    assert libelles.normaliser_libelle(libelle) == attendu


# --- Identifiants et doublons

def test_lignes_copiees_ne_compte_pas_l_original():
    t = transactions({}, {})
    t = pd.concat([t, t.iloc[[0]]], ignore_index=True)
    assert audit.lignes_copiees(t).index.tolist() == [2]
    assert audit.identifiants_en_conflit(t).empty


def test_identifiants_en_conflit():
    t = transactions({"transaction_id": "T9"}, {"transaction_id": "T9", "montant_fcfa": "5"}, {})
    assert ids(audit.identifiants_en_conflit(t)) == ["T9", "T9"]


def test_doublons_autre_identifiant():
    t = transactions({"libelle": "Taxi"}, {"libelle": "Taxi"}, {"libelle": "Taxi", "montant_fcfa": "5"})
    assert ids(audit.doublons_autre_identifiant(t)) == ["T2"]


def test_cles_en_double():
    budgets = pd.DataFrame({"user_id": ["U1", "U1", "U1"], "categorie": ["ALIM", "ALIM", "SANTE"]})
    assert audit.cles_en_double(budgets, ["user_id", "categorie"]).index.tolist() == [0, 1]


# --- Valeurs manquantes et écritures

def test_valeurs_manquantes_y_compris_les_espaces():
    t = transactions({"categorie": ""}, {"categorie": "  "}, {})
    assert ids(audit.valeurs_manquantes(t, "categorie")) == ["T1", "T2"]


def test_ecritures_inconnues_ignore_les_vides():
    t = transactions({"source": "WAVE "}, {"source": "OM"}, {"source": "Wave"}, {"source": ""})
    assert ids(audit.ecritures_inconnues(t, "source", audit.SOURCES)) == ["T1", "T2"]


def test_utilisateurs_inconnus():
    assert ids(audit.utilisateurs_inconnus(transactions({}, {"user_id": "U99"}), UTILISATEURS)) == ["T2"]


# --- Montants

@pytest.mark.parametrize("controle, valeur", [
    (audit.montants_non_numeriques, "5 000 F"),
    (audit.montants_negatifs, "-1000"),
    (audit.montants_nuls, "0"),
    (audit.montants_non_entiers, "10.5"),
])
def test_montants_invalides(controle, valeur):
    t = transactions({}, {"montant_fcfa": valeur})
    assert ids(controle(t)) == ["T2"]


def test_montants_extremes_repere_le_facteur_100():
    t = transactions({}, {}, {}, {"montant_fcfa": "100000"}, {"montant_fcfa": "-100000"}, {"montant_fcfa": "5000"})
    assert ids(audit.montants_extremes(t)) == ["T4", "T5"]


def test_montants_extremes_ignore_un_salaire_mal_etiquete():
    salaire = {"type_operation": "virement_recu", "sens": "credit", "montant_fcfa": "200000", "categorie": "REVENU"}
    frais = {"type_operation": "frais", "categorie": "FRAIS", "montant_fcfa": "500"}
    t = transactions(salaire, salaire, salaire | {"categorie": "FRAIS"}, frais, frais, frais)
    assert audit.montants_extremes(t).empty


def test_montants_extremes_ne_conclut_pas_sans_categorie():
    t = transactions({}, {}, {}, {"montant_fcfa": "100000", "categorie": ""})
    assert audit.montants_extremes(t).empty


# --- Dates

def test_dates_format_francais():
    assert ids(audit.dates_format_francais(transactions({}, {"date_heure": "10/03/2025 12:00"}))) == ["T2"]


def test_dates_illisibles():
    t = transactions({}, {"date_heure": "10/03/2025 12:00"}, {"date_heure": "2025-13-45 00:00:00"})
    assert ids(audit.dates_illisibles(t)) == ["T3"]


def test_dates_hors_periode_inclut_les_deux_bornes():
    t = transactions({"date_heure": "2024-06-30 23:59:59"}, {"date_heure": "2024-07-01 00:00:00"},
                     {"date_heure": "2026-06-30 23:59:59"}, {"date_heure": "2026-07-01 00:00:00"})
    assert ids(audit.dates_hors_periode(t)) == ["T1", "T4"]


def test_dates_avant_inscription():
    t = transactions({"date_heure": "2024-08-01 10:00:00"}, {"date_heure": "2024-08-01 10:00:00", "user_id": "U2"})
    assert ids(audit.dates_avant_inscription(t, UTILISATEURS)) == ["T2"]


# --- Cohérence

def test_sens_incoherents():
    t = transactions({}, {"sens": "credit"}, {"type_operation": "transfert_recu", "sens": "credit"})
    assert ids(audit.sens_incoherents(t)) == ["T2"]


def test_categories_incompatibles_ignore_les_vides():
    salaire = {"type_operation": "virement_recu", "sens": "credit"}
    t = transactions({}, salaire | {"categorie": "FRAIS"}, salaire | {"categorie": "REVENU"}, salaire | {"categorie": ""})
    assert ids(audit.categories_incompatibles(t)) == ["T2"]


def test_categories_minoritaires():
    # « Taxi » : 9 TRANSP contre 1 ALIM, donc fiable. « Envoi » : partagé, donc ambigu.
    taxi = [{"libelle": f"TAXI {100 + i}", "categorie": "TRANSP"} for i in range(9)]
    envoi = [{"libelle": "Envoi", "categorie": c} for c in ["ALIM", "FAMILLE"] * 5]
    t = transactions(*taxi, {"libelle": "taxi", "categorie": "ALIM"}, *envoi)
    assert ids(audit.categories_minoritaires(t, min_lignes=10, min_part=0.9)) == ["T10"]
    assert audit.categories_minoritaires(t, min_lignes=11, min_part=0.9).empty


def test_loyers_des_heberges():
    t = transactions({"categorie": "LOGEM"}, {"categorie": "LOGEM", "user_id": "U2"}, {"user_id": "U2"})
    assert ids(audit.loyers_des_heberges(t, UTILISATEURS)) == ["T2"]


# --- Libellés

def test_libelles_abreges_ignore_les_initiales():
    t = transactions({"libelle": "PAIE. MARC. Boutique"}, {"libelle": "Transfert à Astou K."})
    assert ids(audit.libelles_abreges(t)) == ["T1"]


def test_libelles_espaces():
    t = transactions({"libelle": "Taxi  Yoff"}, {"libelle": " Taxi"}, {"libelle": "Taxi Yoff"})
    assert ids(audit.libelles_espaces(t)) == ["T1", "T2"]


def test_libelles_mot_rare():
    reference = transactions(*[{"libelle": "Transfert"}] * 5)
    t = transactions({"libelle": "TRANSFERT 12"}, {"libelle": "Tranfsert"})
    assert ids(audit.libelles_mot_rare(t, reference, maximum=5)) == ["T2"]


# --- Autres fichiers

def test_ages_hors_bornes():
    assert audit.ages_hors_bornes(UTILISATEURS.assign(age=["25", "7"]))["user_id"].tolist() == ["U2"]


def corrections(**modifications):
    ligne = {"transaction_id": "T1", "user_id": "U1", "libelle": "Boutique 1", "categorie_initiale": "ALIM",
             "categorie_corrigee": "SANTE", "date_correction": "2025-03-11 09:00:00"}
    return pd.DataFrame([ligne | modifications])


def test_corrections_orphelines():
    t = transactions({})
    assert audit.corrections_orphelines(corrections(), t).empty
    assert len(audit.corrections_orphelines(corrections(transaction_id="T404"), t)) == 1
    assert len(audit.corrections_orphelines(corrections(user_id="U2"), t)) == 1


def test_categories_initiales_differentes_ignore_les_vides():
    assert audit.categories_initiales_differentes(corrections(), transactions({})).empty
    assert len(audit.categories_initiales_differentes(corrections(), transactions({"categorie": "RESTO"}))) == 1
    assert audit.categories_initiales_differentes(corrections(), transactions({"categorie": ""})).empty


def test_corrections_completant():
    assert len(audit.corrections_completant(corrections(), transactions({"categorie": ""}),
                                            "categorie", "categorie_initiale")) == 1
    assert len(audit.corrections_completant(corrections(), transactions({"libelle": ""}),
                                            "libelle_train", "libelle")) == 1
    assert audit.corrections_completant(corrections(), transactions({}), "categorie", "categorie_initiale").empty


def test_corrections_avant_operation():
    t = transactions({})
    assert audit.corrections_avant_operation(corrections(), t).empty
    assert len(audit.corrections_avant_operation(corrections(date_correction="2025-03-09 09:00:00"), t)) == 1
