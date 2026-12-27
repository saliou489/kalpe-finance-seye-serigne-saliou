"""Un test par règle de nettoyage, sur de petits tableaux écrits ici (jamais les vraies données)."""

import pandas as pd

from ml import nettoyage
from ml.libelles import apprendre_categories_majoritaires

UTILISATEURS = pd.DataFrame({"user_id": ["U1", "U2"], "logement": ["locataire", "hébergé"]})
SALAIRE = {"type_operation": "virement_recu", "sens": "credit", "categorie": "REVENU"}
VIREMENT = {"type_operation": "virement_emis"}


def transactions(*modifications):
    """Une ligne saine par dictionnaire reçu, avec seulement les champs indiqués changés."""
    lignes = []
    for i, modification in enumerate(modifications, start=1):
        ligne = {"transaction_id": f"T{i}", "user_id": "U1", "date_heure": "2025-03-10 12:00:00",
                 "source": "Wave", "type_operation": "paiement_marchand", "libelle": f"Boutique {i}",
                 "montant_fcfa": "1000", "sens": "debit", "categorie": "ALIM"}
        lignes.append(ligne | modification)
    return pd.DataFrame(lignes)


def corrections(*modifications):
    """Une correction par dictionnaire reçu ; sans argument, un tableau vide avec les bonnes colonnes."""
    base = {"transaction_id": "T1", "user_id": "U1", "libelle": "Boutique 1", "categorie_initiale": "ALIM",
            "categorie_corrigee": "SANTE", "date_correction": "2025-03-11 09:00:00"}
    return pd.DataFrame([base | m for m in modifications], columns=list(base))


def avec_trace(t, c=None):
    return nettoyage.preparer_trace(t, corrections() if c is None else c)


def en_nombres(t):
    return t.assign(montant_fcfa=pd.to_numeric(t["montant_fcfa"]))


# --- Étapes 1 à 3

def test_exclure_copies_garde_l_original_et_les_operations_semblables():
    t = transactions({"libelle": "Taxi"}, {"libelle": "Taxi"})  # même contenu, identifiants différents
    t = pd.concat([t, t.iloc[[0]]], ignore_index=True)
    assert nettoyage.exclure_copies(t).index.tolist() == [0, 1]


def test_corriger_sources():
    ecritures = ["WAVE ", "OM", "banque", "especes", "Espèces", "Orange Money", "Autre"]
    t = nettoyage.corriger_sources(transactions(*[{"source": s} for s in ecritures]))
    assert t["source"].tolist() == ["Wave", "Orange Money", "Banque", "Espèces", "Espèces", "Orange Money", "Autre"]


def test_corriger_dates_met_le_jour_en_premier():
    t = transactions({"date_heure": "01/02/2025 08:30"}, {"date_heure": "2025-02-01 08:30:15"}, {"date_heure": "hier"})
    assert nettoyage.corriger_dates(t)["date_heure"].tolist() == ["2025-02-01 08:30:00", "2025-02-01 08:30:15", "hier"]


def test_corriger_signes_garde_le_montant_d_origine():
    t = nettoyage.corriger_signes(transactions({"montant_fcfa": "-2900"}, {}))
    assert t["montant_fcfa"].tolist() == [2900, 1000]
    assert t["montant_origine"].tolist() == ["-2900", "1000"]


def test_reprendre_libelles_ne_remplace_que_les_vides():
    t = transactions({"libelle": ""}, {"libelle": "Taxi"}, {"libelle": ""})
    c = corrections({"libelle": "CB Sow"}, {"transaction_id": "T2", "libelle": "Autre"})
    assert nettoyage.reprendre_libelles(t, c)["libelle"].tolist() == ["CB Sow", "Taxi", ""]


# --- Étapes 4 à 6

def test_categorie_par_correction_reprend_l_initiale():
    t = transactions({"categorie": "RESTO"}, {"categorie": ""}, {}, {"categorie": "RESTO"})
    c = corrections({}, {"transaction_id": "T2"}, {"transaction_id": "T3"})
    propre = nettoyage.categorie_par_correction(avec_trace(t, c), c)
    assert propre["categorie"].tolist() == ["ALIM", "ALIM", "ALIM", "RESTO"]
    assert propre["regle_categorie"].tolist() == ["correction", "correction", "", ""]
    assert propre["categorie_origine"].tolist() == ["RESTO", "", "ALIM", "RESTO"]


def test_categorie_par_type_seulement_si_elle_est_unique():
    t = transactions(SALAIRE | {"categorie": "FRAIS"}, SALAIRE | {"categorie": ""}, SALAIRE, {"categorie": ""})
    propre = nettoyage.categorie_par_type(avec_trace(t))
    assert propre["categorie"].tolist() == ["REVENU", "REVENU", "REVENU", ""]
    assert propre["regle_categorie"].tolist() == ["type", "type", "", ""]


def test_apprendre_categories_majoritaires():
    taxi = [{"libelle": f"TAXI {100 + i}", "categorie": "TRANSP"} for i in range(19)]
    envoi = [{"libelle": "Envoi", "categorie": c} for c in ["ALIM", "RESTO"] * 10]
    vides = [{"libelle": "Taxi", "categorie": ""}] * 5  # ne comptent pas dans la part
    t = transactions(*taxi, {"libelle": "taxi", "categorie": "ALIM"}, *envoi, *vides, {"libelle": "Rare"})
    assert apprendre_categories_majoritaires(t).to_dict() == {"taxi": "TRANSP"}
    assert apprendre_categories_majoritaires(t, min_part=0.96).empty
    assert apprendre_categories_majoritaires(t, min_lignes=21).empty


def test_categorie_par_libelle_ni_vide_ni_impossible():
    majoritaires = pd.Series({"taxi": "TRANSP", "tontine": "EPARGNE"})
    t = transactions({"libelle": "TAXI 70624"}, {"libelle": "Taxi", "categorie": ""},
                     {"libelle": "Tontine"}, {"libelle": "Inconnu"})  # EPARGNE impossible chez un marchand
    propre = nettoyage.categorie_par_libelle(avec_trace(t), majoritaires)
    assert propre["categorie"].tolist() == ["TRANSP", "", "ALIM", "ALIM"]
    assert propre["regle_categorie"].tolist() == ["libelle", "", "", ""]


def test_vider_impossibles():
    propre = nettoyage.vider_impossibles(avec_trace(transactions({"categorie": "REVENU"}, {})))
    assert propre["categorie"].tolist() == ["", "ALIM"]
    assert propre["regle_categorie"].tolist() == ["impossible", ""]


def test_vider_loyers_heberges():
    loyer = VIREMENT | {"categorie": "LOGEM"}
    propre = nettoyage.vider_loyers_heberges(avec_trace(transactions(loyer, loyer | {"user_id": "U2"})), UTILISATEURS)
    assert propre["categorie"].tolist() == ["LOGEM", ""]
    assert propre["regle_categorie"].tolist() == ["", "loyer_heberge"]


# --- Étape 7 et colonne finale

def test_corriger_montants_extremes_divise_par_100():
    t = en_nombres(transactions({}, {}, {}, {"montant_fcfa": "100000"}, {"montant_fcfa": "5000"}))
    assert nettoyage.corriger_montants_extremes(t)["montant_fcfa"].tolist() == [1000, 1000, 1000, 1000, 5000]


def test_marquer_apprentissage():
    t = transactions({}, {"categorie": ""}, {"libelle": ""})
    assert nettoyage.marquer_apprentissage(t)["apprentissage"].tolist() == [True, False, False]


# --- Enchaînement complet

def test_ordre_categorie_avant_montant():
    # Le salaire est rangé en FRAIS : seul dans sa catégorie, il égale sa médiane et l'erreur est invisible.
    faux = SALAIRE | {"categorie": "FRAIS", "montant_fcfa": "20000000"}
    t = transactions(*[SALAIRE | {"montant_fcfa": "200000"}] * 3, faux)
    assert nettoyage.corriger_montants_extremes(en_nombres(t))["montant_fcfa"].iloc[3] == 20000000
    final = nettoyage.nettoyer(t, corrections(), UTILISATEURS)["final"]
    assert final["montant_fcfa"].tolist() == [200000] * 4
    assert final["categorie"].iloc[3] == "REVENU"


def test_ordre_type_avant_libelle():
    # 10 factures mal classées sur 30 : le libellé n'est fiable à 95 % qu'une fois les factures corrigées.
    facture = {"libelle": "Senelec", "type_operation": "paiement_facture", "categorie": "FACTURE"}
    envoi = {"libelle": "Senelec", "type_operation": "transfert_envoye", "categorie": "FRAIS"}
    t = transactions(*[facture] * 20, *[facture | {"categorie": "ALIM"}] * 10, envoi)
    assert apprendre_categories_majoritaires(t).empty
    etapes = nettoyage.nettoyer(t, corrections(), UTILISATEURS)
    assert apprendre_categories_majoritaires(etapes["type"]).to_dict() == {"senelec": "FACTURE"}
    # FACTURE est impossible pour un transfert, FRAIS aussi : la catégorie est vidée
    assert etapes["final"]["categorie"].iloc[30] == ""


def test_une_correction_d_utilisateur_n_est_jamais_ecrasee():
    # Chaque ligne corrigée serait modifiée par une règle suivante si elle n'était pas protégée
    taxi = [{"libelle": "Taxi", "categorie": "TRANSP"}] * 30
    t = transactions({"libelle": "Taxi", "categorie": "TRANSP"}, SALAIRE, {},
                     VIREMENT | {"user_id": "U2", "categorie": ""}, *taxi)
    c = corrections({"categorie_initiale": "ALIM"},  # contraire au libellé
                    {"transaction_id": "T2", "categorie_initiale": "FAMILLE"},  # contraire au type
                    {"transaction_id": "T3", "categorie_initiale": "FAMILLE"},  # impossible pour le type
                    {"transaction_id": "T4", "user_id": "U2", "categorie_initiale": "LOGEM"})  # loyer d'un hébergé
    etapes = nettoyage.nettoyer(t, c, UTILISATEURS)
    assert apprendre_categories_majoritaires(etapes["type"])["taxi"] == "TRANSP"
    assert etapes["final"]["categorie"].tolist()[:4] == ["ALIM", "FAMILLE", "FAMILLE", "LOGEM"]
    assert set(etapes["final"]["regle_categorie"][:4]) == {"correction"}


def test_le_tableau_d_entree_n_est_pas_modifie():
    t = transactions({"montant_fcfa": "-5", "source": "OM", "date_heure": "01/02/2025 08:30"},
                     {"libelle": "", "categorie": ""}, SALAIRE | {"categorie": "FRAIS"}, {"categorie": "REVENU"})
    t = pd.concat([t, t.iloc[[0]]], ignore_index=True)
    c = corrections({"transaction_id": "T2"})
    copie_t, copie_c = t.copy(deep=True), c.copy(deep=True)
    nettoyage.nettoyer(t, c, UTILISATEURS)
    pd.testing.assert_frame_equal(t, copie_t)
    pd.testing.assert_frame_equal(c, copie_c)
