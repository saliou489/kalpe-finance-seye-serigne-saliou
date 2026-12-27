"""Nettoyage du train : applique les décisions D-02 à D-10 et D-16 et écrit docs/nettoyage.md.

Lancement : python -m ml.nettoyage
Une fonction par règle : elle reçoit un tableau et en renvoie un nouveau, sans modifier l'entrée.
Les fichiers de data/kalpe_datasets/ ne sont jamais modifiés.
"""

import pandas as pd

from ml import audit, config
from ml.libelles import apprendre_categories_majoritaires, normaliser_colonne, normaliser_libelle

# Clés normalisées (sans casse, accents ni espaces en trop) : « WAVE  » devient « wave »
SOURCES_OFFICIELLES = {normaliser_libelle(source): source for source in audit.SOURCES} | {"om": "Orange Money"}

# Types qui n'admettent qu'une catégorie : elle se déduit sans risque
CATEGORIE_UNIQUE = {type_: cats[0] for type_, cats in audit.CATEGORIES_PAR_TYPE.items() if len(cats) == 1}

FACTEUR_ERREUR = 100


# --- Étapes 1 à 3 : copies, écritures, libellés -----------------------------

def exclure_copies(t):
    """D-02 : garde la première de deux lignes entièrement identiques."""
    return t.drop_duplicates()


def corriger_sources(t):
    """D-03. Une écriture inconnue reste telle quelle : on ne détruit pas ce qu'on ne comprend pas."""
    officielle = normaliser_colonne(t["source"]).map(SOURCES_OFFICIELLES)
    return t.assign(source=officielle.fillna(t["source"]))


def corriger_dates(t):
    """D-04 : AAAA-MM-JJ HH:MM:SS partout. Une date illisible reste telle quelle."""
    dates = audit.lire_dates(t["date_heure"]).dt.strftime("%Y-%m-%d %H:%M:%S")
    return t.assign(date_heure=dates.fillna(t["date_heure"]))


def corriger_signes(t):
    """D-05 : le sens est déjà dans `sens`. Un montant illisible provoque une erreur, pour ne pas passer inaperçu."""
    return t.assign(montant_origine=t["montant_fcfa"], montant_fcfa=pd.to_numeric(t["montant_fcfa"]).abs())


def reprendre_libelles(t, corrections):
    """D-08 : une correction porte le libellé que le train a perdu."""
    connu = t["transaction_id"].map(corrections.set_index("transaction_id")["libelle"]).astype("str").fillna("")
    return t.assign(libelle=t["libelle"].where(t["libelle"] != "", connu))


# --- Étapes 4 à 6 : catégories ----------------------------------------------

def preparer_trace(t, corrections):
    """Garde la catégorie de départ et repère les lignes dont la catégorie est certaine."""
    return t.assign(categorie_origine=t["categorie"], regle_categorie="",
                    connue_par_correction=t["transaction_id"].isin(corrections["transaction_id"]))


def changer_categorie(t, lignes, valeurs, regle):
    """Remplace la catégorie des lignes choisies et note la règle ; rien n'est noté si elle était déjà bonne."""
    lignes = lignes & (t["categorie"] != valeurs)
    return t.assign(categorie=t["categorie"].mask(lignes, valeurs),
                    regle_categorie=t["regle_categorie"].mask(lignes, regle))


def categorie_par_correction(t, corrections):
    """D-07, D-09 : `categorie_initiale`, et non `categorie_corrigee` qui ne vaut que pour cet utilisateur."""
    initiale = t["transaction_id"].map(corrections.set_index("transaction_id")["categorie_initiale"])
    return changer_categorie(t, t["connue_par_correction"], initiale, "correction")


def categorie_par_type(t):
    """D-07, D-09 : une facture ne peut être que FACTURE."""
    unique = t["type_operation"].map(CATEGORIE_UNIQUE)
    return changer_categorie(t, unique.notna() & ~t["connue_par_correction"], unique, "type")


def categorie_par_libelle(t, majoritaires):
    """D-09 : applique des catégories apprises ailleurs (`apprendre_categories_majoritaires`).

    Une catégorie vide reste vide : le modèle apprendrait sinon nos propres suppositions.
    """
    attendue = normaliser_colonne(t["libelle"]).map(majoritaires).astype("str").fillna("")
    impossibles = audit.categories_incompatibles(t.assign(categorie=attendue)).index
    lignes = ((attendue != "") & ~t.index.isin(impossibles) & (t["categorie"] != "") & ~t["connue_par_correction"])
    return changer_categorie(t, lignes, attendue, "libelle")


def vider_impossibles(t):
    """D-09 : la catégorie est fausse, mais la bonne est inconnue."""
    lignes = t.index.isin(audit.categories_incompatibles(t).index) & ~t["connue_par_correction"]
    return changer_categorie(t, lignes, "", "impossible")


def vider_loyers_heberges(t, utilisateurs):
    """D-09 : un hébergé ne paie pas de loyer."""
    lignes = t.index.isin(audit.loyers_des_heberges(t, utilisateurs).index) & ~t["connue_par_correction"]
    return changer_categorie(t, lignes, "", "loyer_heberge")


# --- Étape 7 et colonne finale ----------------------------------------------

def corriger_montants_extremes(t):
    """D-06 : en dernier, car la médiane se calcule par catégorie corrigée."""
    extremes = t.index.isin(audit.montants_extremes(t).index)
    return t.assign(montant_fcfa=t["montant_fcfa"].mask(extremes, t["montant_fcfa"] // FACTEUR_ERREUR))


def marquer_apprentissage(t):
    """D-07, D-08 : sans catégorie ou sans libellé, il n'y a rien à apprendre."""
    return t.assign(apprentissage=(t["categorie"] != "") & (t["libelle"] != ""))


def etapes_finales(t, majoritaires, utilisateurs):
    """Étapes 5 à 7 et colonne finale. À part, pour que l'évaluation les rejoue avec une règle apprise sans tricher."""
    etapes = {"libelle": categorie_par_libelle(t, majoritaires)}
    etapes["impossibles"] = vider_impossibles(etapes["libelle"])
    etapes["loyers"] = vider_loyers_heberges(etapes["impossibles"], utilisateurs)
    etapes["montants"] = corriger_montants_extremes(etapes["loyers"])
    etapes["final"] = marquer_apprentissage(etapes["montants"])
    return etapes


def nettoyer(brut, corrections, utilisateurs):
    """Applique les règles dans l'ordre. Renvoie le tableau obtenu après chaque étape, pour pouvoir compter."""
    etapes = {"brut": brut}
    etapes["copies"] = exclure_copies(brut)
    etapes["sources"] = corriger_sources(etapes["copies"])
    etapes["dates"] = corriger_dates(etapes["sources"])
    etapes["signes"] = corriger_signes(etapes["dates"])
    etapes["libelles"] = reprendre_libelles(etapes["signes"], corrections)
    etapes["trace"] = preparer_trace(etapes["libelles"], corrections)
    etapes["correction"] = categorie_par_correction(etapes["trace"], corrections)
    etapes["type"] = categorie_par_type(etapes["correction"])
    majoritaires = apprendre_categories_majoritaires(etapes["type"])
    return etapes | etapes_finales(etapes["type"], majoritaires, utilisateurs)


# --- Rapport ----------------------------------------------------------------

def modifiees(avant, apres, colonne):
    """Lignes dont la colonne a changé entre deux étapes, avec l'ancienne valeur dans `avant`."""
    ancienne = avant.loc[apres.index, colonne]
    return apres.assign(avant=ancienne)[ancienne != apres[colonne]]


def ligne_rapport(numero, regle, lignes, colonne, decision):
    """Une ligne du tableau : nombre de lignes touchées et premier exemple."""
    if len(lignes) == 0:
        exemple = "aucun"
    else:
        premiere = lignes.iloc[0]
        exemple = f"{premiere['transaction_id']} : « {premiere['avant']} » → « {premiere[colonne]} »".replace("|", "/")
    return f"| {numero} | {regle} | {audit.nombre(len(lignes))} | {exemple} | {decision} |"


def montants_suspects_sans_categorie(t):
    """Limite connue de D-06 : sans catégorie, seule la médiane du type permet de soupçonner le montant."""
    mediane = t.groupby(["user_id", "type_operation"])["montant_fcfa"].transform("median")
    return t[(t["categorie"] == "") & (t["montant_fcfa"] > config.SEUIL_EXTREME * mediane)]


def ecrire_etapes(e):
    """Tableau des règles ; chaque compte compare le tableau avant et après l'étape."""
    copies = audit.lignes_copiees(e["brut"])
    exemple = f"{copies.iloc[0]['transaction_id']} : deux lignes → une" if len(copies) else "aucun"
    # Le montant est du texte avant l'étape des signes et un nombre après : on compare des nombres
    en_nombres = e["dates"].assign(montant_fcfa=pd.to_numeric(e["dates"]["montant_fcfa"]))

    par_correction = modifiees(e["trace"], e["correction"], "categorie")
    par_type = modifiees(e["correction"], e["type"], "categorie")
    lignes = [
        f"| 1 | Copie exclue | {audit.nombre(len(copies))} | {exemple} | D-02 |",
        ligne_rapport(2, "`source` officielle", modifiees(e["copies"], e["sources"], "source"), "source", "D-03"),
        ligne_rapport(2, "Date au format unique", modifiees(e["sources"], e["dates"], "date_heure"),
                      "date_heure", "D-04"),
        ligne_rapport(2, "Montant en valeur absolue", modifiees(en_nombres, e["signes"], "montant_fcfa"),
                      "montant_fcfa", "D-05"),
        ligne_rapport(3, "Libellé repris d'une correction", modifiees(e["signes"], e["libelles"], "libelle"),
                      "libelle", "D-08"),
    ]
    for source, touchees in [("une correction", par_correction), ("le type", par_type)]:
        vide = touchees["avant"] == ""
        lignes.append(ligne_rapport(4, f"Catégorie fausse corrigée par {source}", touchees[~vide], "categorie", "D-09"))
        lignes.append(ligne_rapport(4, f"Catégorie vide remplie par {source}", touchees[vide], "categorie", "D-07"))
    return lignes + [
        ligne_rapport(5, "Catégorie fausse corrigée par le libellé",
                      modifiees(e["type"], e["libelle"], "categorie"), "categorie", "D-09"),
        ligne_rapport(6, "Catégorie impossible pour le type, vidée",
                      modifiees(e["libelle"], e["impossibles"], "categorie"), "categorie", "D-09"),
        ligne_rapport(6, "Loyer d'un hébergé, catégorie vidée",
                      modifiees(e["impossibles"], e["loyers"], "categorie"), "categorie", "D-09"),
        ligne_rapport(7, "Montant divisé par 100",
                      modifiees(e["loyers"], e["montants"], "montant_fcfa"), "montant_fcfa", "D-06"),
    ]


def ecrire_bilan(brut, final, utilisateurs):
    """Avant/après, avec les contrôles de l'audit : ce sont eux qui disent si le nettoyage a marché."""
    controles = [
        ("Lignes", lambda t: t),
        ("Copies", audit.lignes_copiees),
        ("`source` non officielle", lambda t: audit.ecritures_inconnues(t, "source", audit.SOURCES)),
        ("Dates JJ/MM/AAAA", audit.dates_format_francais),
        ("Montants négatifs", audit.montants_negatifs),
        ("Montants 100 fois trop grands", audit.montants_extremes),
        ("Catégories impossibles pour le type", audit.categories_incompatibles),
        ("Loyers d'hébergés", lambda t: audit.loyers_des_heberges(t, utilisateurs)),
        ("Sans catégorie", lambda t: audit.valeurs_manquantes(t, "categorie")),
        ("Sans libellé", lambda t: audit.valeurs_manquantes(t, "libelle")),
        ("Utilisables pour apprendre", lambda t: t[(t["categorie"] != "") & (t["libelle"] != "")]),
    ]
    return [f"| {nom} | {audit.nombre(len(controle(brut)))} | {audit.nombre(len(controle(final)))} |"
            for nom, controle in controles]


def ecrire_rapport(etapes, test, utilisateurs):
    """Assemble docs/nettoyage.md ; chaque chiffre est calculé."""
    final = etapes["final"]
    test_propre = corriger_dates(corriger_sources(exclure_copies(test)))
    etat_test = "aucune ligne retirée ni modifiée" if test_propre.equals(test) else "ATTENTION, le test serait modifié"
    return "\n".join([
        "# Nettoyage du train",
        "",
        "> Fichier généré par `python -m ml.nettoyage` : ne pas le modifier à la main.",
        "> Règles validées dans `docs/decisions.md`. Les fichiers d'origine ne sont pas modifiés.",
        "",
        "## Règles, dans l'ordre d'application",
        "",
        "| Étape | Règle | Lignes touchées | Exemple avant → après | Décision |",
        "|---|---|---|---|---|",
        *ecrire_etapes(etapes),
        "",
        "## Avant et après",
        "",
        "| Contrôle | Avant | Après |",
        "|---|---|---|",
        *ecrire_bilan(etapes["brut"], final, utilisateurs),
        "",
        "## À savoir",
        "",
        "- Variantes de libellés (D-10, D-16) : toutes conservées telles quelles ; la normalisation ne sert qu'à comparer.",
        "- Une catégorie connue par une correction n'est jamais modifiée par les règles suivantes.",
        f"- Test : {audit.nombre(len(test))} lignes, {etat_test} par les règles 1 et 2.",
        "- Colonnes ajoutées : `montant_origine`, `categorie_origine`, `regle_categorie`, `connue_par_correction`, "
        "`apprentissage`.",
        f"- Limite : {len(montants_suspects_sans_categorie(final))} lignes sans catégorie ont un montant supérieur à "
        f"{config.SEUIL_EXTREME} fois la médiane de l'utilisateur pour ce type. Non traitées : à revoir quand le modèle "
        "les aura classées.",
        "",
    ])


def main():
    brut, test, corrections, utilisateurs = [audit.charger(f) for f in [
        "transactions_train.csv", "transactions_test.csv", "corrections_utilisateurs.csv", "utilisateurs.csv"]]
    etapes = nettoyer(brut, corrections, utilisateurs)

    config.DONNEES_PROPRES.mkdir(parents=True, exist_ok=True)
    etapes["final"].to_csv(config.DONNEES_PROPRES / "transactions_train.csv", index=False, encoding="utf-8")
    texte = ecrire_rapport(etapes, test, utilisateurs)
    (config.DOCS / "nettoyage.md").write_text(texte, encoding="utf-8", newline="\n")
    print("Fichiers écrits : data/propre/transactions_train.csv et docs/nettoyage.md")


if __name__ == "__main__":
    main()
