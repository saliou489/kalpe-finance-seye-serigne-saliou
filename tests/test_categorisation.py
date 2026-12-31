"""Baseline, modèle, validation par utilisateur et fichier noté, sur de petits tableaux écrits ici."""

import joblib
import pandas as pd
import pytest

from ml import categorisation, config, erreurs, evaluer, regles

CODES = {"ALIM", "RESTO", "TRANSP", "LOGEM", "FACTURE", "TELECOM", "SANTE", "EDUC", "LOISIR", "HABILL", "FAMILLE",
         "FRAIS", "EPARGNE", "RETRAIT", "REVENU"}
CSV_NOTE = config.PREDICTIONS / "categories_test.csv"
TEST_FOURNI = config.DONNEES / "transactions_test.csv"
UTILISATEURS = pd.DataFrame({"user_id": [f"U{i}" for i in range(6)], "logement": "locataire"})


def operations(*lignes):
    """Tableau (libellé, montant, sens), avec les autres colonnes dont l'évaluation a besoin."""
    t = pd.DataFrame(lignes, columns=["libelle", "montant_fcfa", "sens"])
    return t.assign(type_operation="paiement_marchand")


# --- Baseline

@pytest.mark.parametrize("libelle, sens, attendue", [
    ("Achat BOULANGERIE Niang 7", "debit", "ALIM"),
    ("Recharge Woyofal", "debit", "FACTURE"),
    ("Recharge 76*****92", "debit", "TELECOM"),
    ("Commission retrait", "debit", "FRAIS"),
    ("Retrait DAB", "debit", "RETRAIT"),
    ("Course moto", "debit", "TRANSP"),
    ("Envoi 77*****73 courses", "debit", "ALIM"),
    ("Transfert à Fatou S.", "debit", "FAMILLE"),  # aucun mot-clé : réponse par défaut d'un envoi
    ("Serigne Business", "debit", "ALIM"),  # aucun mot-clé : réponse par défaut d'un achat
    ("Loyer juin", "credit", "REVENU"),  # l'argent entre
])
def test_baseline(libelle, sens, attendue):
    assert regles.predire(operations((libelle, 1000, sens))).tolist() == [attendue]


def test_baseline_ne_connait_que_les_codes_officiels():
    assert set(regles.MOTS_CLES) | {"REVENU", regles.ENVOI_PAR_DEFAUT, regles.ACHAT_PAR_DEFAUT} == CODES


# --- Chaîne du modèle

@pytest.fixture(scope="module")
def petit_modele():
    exemples = operations(*[("Achat Restaurant Awa", 3000, "debit"), ("Taxi Yoff", 1500, "debit"),
                            ("Salaire juin", 200000, "credit"), ("Groupe Kane", 5000, "debit"),
                            ("Groupe Kane 3", 5000, "debit")] * 20)
    return categorisation.creer_modele().fit(exemples, ["RESTO", "TRANSP", "REVENU", "ALIM", "LOISIR"] * 20)


def test_modele_supporte_les_variantes_et_les_petits_numeros(petit_modele):
    t = operations(("PAIEMENT RESAURANT AWA", 2500, "debit"), ("taxi", 1000, "debit"),
                   ("CB GROUPE KANE", 5000, "debit"), ("CB GROUPE KANE 3", 5000, "debit"))
    categories, scores = categorisation.predire(petit_modele, t)
    assert categories.tolist() == ["RESTO", "TRANSP", "ALIM", "LOISIR"]
    assert ((scores > 0) & (scores <= 1)).all()


def test_modele_repond_toujours_meme_a_l_inconnu(petit_modele):
    t = operations(("", 1, "debit"), ("???", 2_000_000_000, "debit"), ("Zzz", 700, "autre"))
    categories, scores = categorisation.predire(petit_modele, t)
    assert set(categories) <= CODES and pd.Series(scores).between(0, 1).all()


def test_modele_enregistre_puis_relu_donne_les_memes_reponses(petit_modele, tmp_path):
    joblib.dump(petit_modele, tmp_path / "modele.joblib")
    t = operations(("Restaurant", 2500, "debit"), ("Taxi", 1000, "debit"))
    avant, apres = petit_modele.predict_proba(t), joblib.load(tmp_path / "modele.joblib").predict_proba(t)
    assert (avant == apres).all()


# --- Validation sans fuite

def historique(libelle, utilisateur, categories):
    """Opérations d'un utilisateur chez un commerce, comme à la sortie de l'étape 4 du nettoyage."""
    t = operations(*[(libelle, 1000, "debit")] * len(categories))
    return t.assign(user_id=utilisateur, categorie=categories, regle_categorie="", connue_par_correction=False)


def test_aucun_utilisateur_commun_entre_entrainement_et_validation():
    t = pd.concat([historique("Taxi", u, ["TRANSP"] * 5) for u in UTILISATEURS["user_id"]], ignore_index=True)
    vus = []
    for entrainement, validation in evaluer.decouper(t, groupes=3):
        assert not set(t["user_id"].iloc[entrainement]) & set(t["user_id"].iloc[validation])
        vus += validation.tolist()
    assert sorted(vus) == t.index.tolist()  # chaque ligne est évaluée une fois et une seule


def test_la_regle_du_libelle_s_apprend_sans_la_validation():
    # « Taxi » est connu de l'entraînement ; « Bus » n'est fréquent que chez l'utilisateur évalué
    erreur = ["TRANSP"] * 39 + ["ALIM"]
    t = pd.concat([historique("Taxi", "U1", erreur), historique("Taxi", "U2", ["ALIM"]),
                   historique("Bus", "U2", erreur)], ignore_index=True)
    appris, evalue = evaluer.preparer_groupe(t, range(40), range(40, 81), UTILISATEURS)
    assert set(appris["categorie"]) == {"TRANSP"}
    taxi, bus = evalue.iloc[0], evalue.iloc[-1]
    assert (taxi["sans_regle"], taxi["avec_regle"]) == ("ALIM", "TRANSP")
    assert (bus["sans_regle"], bus["avec_regle"]) == ("ALIM", "ALIM")


def test_etiquettes_fausses_retirees_mais_mesurees():  # RV02 n° 4
    # Un achat ne peut pas être un salaire : l'étape 6 vide l'étiquette, sans connaître la bonne
    t = pd.concat([historique("Taxi", "U1", ["TRANSP"] * 20), historique("Taxi", "U2", ["TRANSP", "TRANSP", "REVENU", ""])],
                  ignore_index=True)
    _, evalue = evaluer.preparer_groupe(t, range(20), range(20, 24), UTILISATEURS)
    assert evalue["sans_regle"].tolist() == ["TRANSP", "TRANSP", "", ""]
    assert evalue["avant_retrait"].tolist() == ["TRANSP", "TRANSP", "REVENU", ""]
    evalue = evalue.assign(groupe=1, modele="TRANSP", modele_nouveaux="TRANSP")
    assert len(evaluer.etiquettes_retirees(evalue)) == 1
    # Comptée : TRANSP a 2 justes sur 3 réponses (F1 de 0,8), REVENU n'est jamais trouvé (F1 de 0)
    assert "| 1,000 | 0,400 |" in "\n".join(evaluer.ecrire_etiquettes_retirees(evalue))


def test_part_de_commerces_nouveaux():
    train = operations(*[("Achat Taxi Yoff", 1000, "debit")] * 10)
    test = operations(*[("CB TAXI YOFF", 1000, "debit"), ("Groupe Kane", 1000, "debit")] * 10, ("Rare", 1000, "debit"))
    assert evaluer.part_commerces_nouveaux(train, test) == 0.5


def test_cacher_un_commerce_cache_aussi_ses_variantes():
    kane = ["Groupe Kane"] * 10 + ["CB GROUPE KANE", "Gropue Kane", "Groupe Kane Yoff"]
    t = operations(*[(libelle, 1000, "debit") for libelle in kane + ["Taxi Medina"] * 10])
    restants = [set(evaluer.cacher_commerces(t, 0.5, graine)["libelle"]) for graine in range(10)]
    assert all(r in ({"Taxi Medina"}, set(kane)) for r in restants)  # l'un ou l'autre, jamais un mélange
    assert {"Taxi Medina"} in restants
    assert evaluer.cacher_commerces(t, 0, 1).equals(t)


def test_f1_macro_ignore_les_etiquettes_vides():
    evalue = pd.DataFrame({"sans_regle": ["ALIM", "RESTO", ""], "modele": ["ALIM", "RESTO", "ALIM"]})
    assert evaluer.f1_macro(evalue, "sans_regle", "modele") == 1


# --- Causes d'erreur

def test_grouper_causes_ignore_les_bonnes_reponses():
    v = pd.DataFrame([("envoi", 0.5), ("transfert a fatou s.", 0.99), ("station shop baobab yoff", 0.6),
                      ("taxi", 0.99), ("keu rbabacar", 0.6), ("transfert a awa s. loyer", 0.6), ("envoi", 0.5)],
                     columns=["commerce", "score"]).assign(juste=[False] * 6 + [True])
    assert erreurs.grouper_causes(v).tolist() == [erreurs.ENVOI, erreurs.ENVOI, erreurs.MIXTE, erreurs.ETIQUETTE,
                                                  erreurs.DEFORME, erreurs.DEFORME]


# --- Fichier noté

def test_format_de_categories_test():
    assert CSV_NOTE.read_bytes().startswith(b"transaction_id,categorie_predite\n")  # ni BOM, ni autre séparateur
    p = pd.read_csv(CSV_NOTE, dtype=str, keep_default_na=False, encoding="utf-8")
    assert list(p.columns) == ["transaction_id", "categorie_predite"]
    assert len(p) == 64465
    assert p["transaction_id"].is_unique
    assert set(p["categorie_predite"]) <= CODES  # une valeur vide n'est pas un code


@pytest.mark.skipif(not TEST_FOURNI.is_file(), reason="data/ absent : contrôle à lancer sur le PC")
def test_memes_identifiants_que_le_test_et_dans_le_meme_ordre():
    predits, fournis = [pd.read_csv(f, dtype=str, usecols=["transaction_id"], encoding="utf-8")["transaction_id"]
                        for f in (CSV_NOTE, TEST_FOURNI)]
    assert predits.tolist() == fournis.tolist()
