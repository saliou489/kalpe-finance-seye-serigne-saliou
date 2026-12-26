"""Audit des données : compte les anomalies et écrit docs/audit_anomalies.md.

Lancement : python -m ml.audit
Chaque contrôle reçoit un tableau et renvoie les lignes concernées. Aucune donnée n'est modifiée.
"""

import re
import unicodedata
from functools import lru_cache

import pandas as pd

from ml import config

SOURCES = ["Wave", "Orange Money", "Banque", "Espèces"]

SENS_PAR_TYPE = {
    "paiement_marchand": "debit",
    "transfert_envoye": "debit",
    "virement_emis": "debit",
    "paiement_facture": "debit",
    "achat_credit": "debit",
    "retrait": "debit",
    "frais": "debit",
    "transfert_recu": "credit",
    "virement_recu": "credit",
}

# Catégories possibles pour chaque type : une facture ne peut pas être un salaire
CATEGORIES_PAR_TYPE = {
    "paiement_facture": ["FACTURE"],
    "achat_credit": ["TELECOM"],
    "frais": ["FRAIS"],
    "retrait": ["RETRAIT"],
    "transfert_recu": ["REVENU"],
    "virement_recu": ["REVENU"],
    "virement_emis": ["EPARGNE", "LOGEM"],
    "paiement_marchand": ["ALIM", "RESTO", "TRANSP", "HABILL", "LOISIR", "SANTE", "EDUC"],
    "transfert_envoye": ["ALIM", "RESTO", "TRANSP", "HABILL", "LOISIR", "SANTE", "EDUC",
                         "FAMILLE", "EPARGNE", "LOGEM"],
}


# --- Outils -----------------------------------------------------------------

def charger(nom):
    """Tout lire en texte : pandas ne doit ni convertir ni masquer une anomalie."""
    return pd.read_csv(config.DONNEES / nom, dtype=str, keep_default_na=False, encoding="utf-8")


def en_nombre(colonne):
    return pd.to_numeric(colonne, errors="coerce")


def lire_dates(colonne):
    """Lit les deux formats présents ; une date illisible devient NaT."""
    iso = pd.to_datetime(colonne, format="%Y-%m-%d %H:%M:%S", errors="coerce")
    francais = pd.to_datetime(colonne, format="%d/%m/%Y %H:%M", errors="coerce")
    return iso.fillna(francais)


@lru_cache(maxsize=None)  # les mêmes libellés reviennent dans plusieurs contrôles
def normaliser_libelle(libelle):
    """Retire casse, accents, chiffres et espaces en trop, pour comparer deux écritures."""
    texte = unicodedata.normalize("NFKD", libelle.lower())
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return " ".join(re.sub(r"[\d*]+", " ", texte).split())


def normaliser_colonne(colonne):
    """Normalise chaque libellé distinct une seule fois : bien plus rapide."""
    return colonne.map({texte: normaliser_libelle(texte) for texte in colonne.unique()})


# --- Identifiants et doublons -----------------------------------------------

def lignes_copiees(t):
    """Copies d'une ligne déjà vue, identique sur toutes les colonnes (l'original n'est pas compté)."""
    return t[t.duplicated()]


def identifiants_en_conflit(t):
    """Même identifiant, mais contenu différent."""
    distinctes = t.drop_duplicates()
    return distinctes[distinctes.duplicated("transaction_id", keep=False)]


def doublons_autre_identifiant(t):
    """Contenu identique sous des identifiants différents."""
    distinctes = t.drop_duplicates()
    contenu = [c for c in t.columns if c != "transaction_id"]
    return distinctes[distinctes.duplicated(contenu)]


def cles_en_double(t, cles):
    return t[t.duplicated(cles, keep=False)]


# --- Valeurs manquantes et écritures ----------------------------------------

def valeurs_manquantes(t, colonne):
    return t[t[colonne].str.strip() == ""]


def ecritures_inconnues(t, colonne, valides):
    """Valeurs remplies mais absentes de la liste officielle (casse, espace, abréviation)."""
    remplie = t[colonne].str.strip() != ""
    return t[remplie & ~t[colonne].isin(valides)]


def utilisateurs_inconnus(t, utilisateurs):
    return t[~t["user_id"].isin(utilisateurs["user_id"])]


# --- Montants ---------------------------------------------------------------

def montants_non_numeriques(t, colonne="montant_fcfa"):
    return t[en_nombre(t[colonne]).isna()]


def montants_negatifs(t, colonne="montant_fcfa"):
    return t[en_nombre(t[colonne]) < 0]


def montants_nuls(t, colonne="montant_fcfa"):
    return t[en_nombre(t[colonne]) == 0]


def montants_non_entiers(t, colonne="montant_fcfa"):
    montant = en_nombre(t[colonne])
    return t[montant.notna() & (montant % 1 != 0)]


def montants_extremes(t, seuil=config.SEUIL_EXTREME):
    """Montant > seuil x la médiane de l'utilisateur, pour sa catégorie ET pour son type.

    Les deux à la fois : un salaire rangé par erreur en FRAIS paraît énorme pour un frais,
    mais il est normal pour un virement reçu. Sans catégorie, on ne conclut pas.
    """
    montant = en_nombre(t["montant_fcfa"]).abs()
    mediane_categorie = montant.groupby([t["user_id"], t["categorie"]]).transform("median")
    mediane_type = montant.groupby([t["user_id"], t["type_operation"]]).transform("median")
    extreme = (montant > seuil * mediane_categorie) & (montant > seuil * mediane_type)
    return t[extreme & (t["categorie"] != "")]


# --- Dates ------------------------------------------------------------------

def dates_format_francais(t):
    return t[t["date_heure"].str.fullmatch(r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}")]


def dates_illisibles(t, colonne="date_heure"):
    return t[lire_dates(t[colonne]).isna()]


def dates_hors_periode(t):
    jour = lire_dates(t["date_heure"]).dt.normalize()
    return t[(jour < config.DATE_DEBUT) | (jour > config.DATE_FIN)]


def dates_avant_inscription(t, utilisateurs):
    inscription = t["user_id"].map(utilisateurs.set_index("user_id")["date_inscription"])
    return t[lire_dates(t["date_heure"]) < pd.to_datetime(inscription)]


# --- Cohérence entre colonnes -----------------------------------------------

def sens_incoherents(t):
    """Le type impose le sens : un retrait est toujours un débit."""
    return t[t["sens"] != t["type_operation"].map(SENS_PAR_TYPE)]


def categories_incompatibles(t):
    """Catégorie remplie mais impossible pour ce type d'opération."""
    permis = {(type_, cat) for type_, cats in CATEGORIES_PAR_TYPE.items() for cat in cats}
    possible = pd.Series(list(zip(t["type_operation"], t["categorie"])), index=t.index).isin(permis)
    return t[(t["categorie"] != "") & ~possible]


def categories_minoritaires(t, min_lignes=config.LIBELLE_MIN_LIGNES, min_part=config.LIBELLE_MIN_PART):
    """Lignes classées autrement que la quasi-totalité des lignes de même libellé."""
    connues = t[(t["categorie"] != "") & (t["libelle"] != "")]
    libelle = normaliser_colonne(connues["libelle"])
    comptes = connues.groupby([libelle, "categorie"]).size()
    total = comptes.groupby(level=0).sum()
    maximum = comptes.groupby(level=0).max()
    dominante = comptes.groupby(level=0).idxmax().map(lambda cle: cle[1])
    fiables = dominante[(total >= min_lignes) & (maximum / total >= min_part)]
    attendue = libelle.map(fiables)
    return connues[attendue.notna() & (connues["categorie"] != attendue)]


def loyers_des_heberges(t, utilisateurs):
    """LOGEM chez un utilisateur hébergé, qui n'a pas de loyer à payer."""
    logement = t["user_id"].map(utilisateurs.set_index("user_id")["logement"])
    return t[(t["categorie"] == "LOGEM") & (logement == "hébergé")]


# --- Libellés : à normaliser, jamais à supprimer ----------------------------

def libelles_abreges(t):
    """Un mot d'au moins 3 lettres suivi d'un point (« marc. »), pas une initiale (« Astou K. »)."""
    return t[t["libelle"].str.contains(r"[^\W\d_]{3,}\.")]


def libelles_espaces(t):
    """Espace en trop, au bord ou au milieu."""
    return t[t["libelle"] != t["libelle"].str.split().str.join(" ")]


def libelles_mot_rare(t, reference, maximum=config.MOT_RARE_MAX):
    """Libellés contenant un mot d'au moins 4 lettres presque jamais vu : faute de frappe probable."""
    motif = r"[a-z]{4,}"
    mots_reference = normaliser_colonne(reference["libelle"]).str.findall(motif).explode()
    comptes = mots_reference.value_counts()
    frequents = set(comptes[comptes >= maximum].index)
    libelles = normaliser_colonne(t["libelle"])
    rares = {texte for texte in libelles.unique() if set(re.findall(motif, texte)) - frequents}
    return t[libelles.isin(rares)]


# --- Autres fichiers --------------------------------------------------------

def ages_hors_bornes(utilisateurs, minimum=18, maximum=100):
    return utilisateurs[~en_nombre(utilisateurs["age"]).between(minimum, maximum)]


def joindre_transactions(corrections, t):
    """Ajoute à chaque correction sa transaction (colonnes suffixées par _train)."""
    return corrections.merge(t.drop_duplicates("transaction_id"), on="transaction_id",
                             how="left", suffixes=("", "_train"))


def corrections_orphelines(corrections, t):
    """Transaction introuvable dans le train, ou appartenant à un autre utilisateur."""
    jointes = joindre_transactions(corrections, t)
    return jointes[jointes["user_id"] != jointes["user_id_train"]]


def categories_initiales_differentes(corrections, t):
    """Le train contient une catégorie, mais pas celle que la correction dit initiale."""
    jointes = joindre_transactions(corrections, t)
    remplie = jointes["categorie"].notna() & (jointes["categorie"] != "")
    return jointes[remplie & (jointes["categorie"] != jointes["categorie_initiale"])]


def corrections_completant(corrections, t, colonne, valeur):
    """Champ vide dans le train, alors que la correction donne sa valeur."""
    jointes = joindre_transactions(corrections, t)
    return jointes[(jointes[colonne] == "") & (jointes[valeur] != "")]


def corrections_avant_operation(corrections, t):
    jointes = joindre_transactions(corrections, t)
    return jointes[lire_dates(jointes["date_correction"]) < lire_dates(jointes["date_heure"])]


# --- Rapport ----------------------------------------------------------------

def nombre(n):
    return f"{n:,}".replace(",", " ")


def pourcent(part, decimales=1):
    return f"{100 * part:.{decimales}f} %".replace(".", ",")


def exemple(lignes, colonnes):
    """Première ligne concernée, avec les seules colonnes utiles."""
    premiere = lignes.iloc[0]
    cle = lignes.columns[0]
    valeurs = ", ".join(f"{c}=« {premiere[c]} »" for c in colonnes)
    return f"{premiere[cle]} : {valeurs}".replace("|", "/")


def controler_transactions(train, test, utilisateurs, categories):
    """Liste (anomalie, contrôle, colonnes de l'exemple, proposition, pourquoi), du plus au moins gênant.

    Le contrôle est une fonction : on l'applique au train, au train sans copies et au test.
    """
    codes = categories["code"].tolist()
    controles = [
        ("Montant 100 fois trop grand", montants_extremes, ["libelle", "montant_fcfa", "categorie"],
         "Corriger : diviser par 100", "Peu de lignes, mais elles faussent les totaux et la prévision (D-06)"),
        ("Catégorie impossible pour le type d'opération", categories_incompatibles,
         ["type_operation", "libelle", "categorie"],
         "Corriger si le type n'admet qu'une catégorie, sinon traiter comme manquante",
         "Un salaire ne peut pas être un frais : l'étiquette est fausse (D-09)"),
        ("Catégorie contraire à presque toutes les lignes de même libellé", categories_minoritaires,
         ["libelle", "categorie"], "Corriger : catégorie majoritaire du libellé",
         "Même commerce, mauvaise étiquette : le modèle apprendrait une erreur (D-09)"),
        ("Loyer chez un utilisateur hébergé", lambda t: loyers_des_heberges(t, utilisateurs),
         ["user_id", "libelle", "categorie"], "Traiter comme catégorie manquante",
         "Un hébergé ne paie pas de loyer : l'étiquette est fausse (D-09)"),
        ("Ligne copiée (toutes colonnes identiques)", lignes_copiees, ["date_heure", "libelle", "montant_fcfa"],
         "Exclure la copie, garder l'original", "Même identifiant : l'opération serait comptée deux fois (D-02)"),
        ("Catégorie manquante", lambda t: valeurs_manquantes(t, "categorie"), ["libelle", "montant_fcfa"],
         "Exclure de l'entraînement, conserver pour la prévision",
         "Rien à apprendre, mais la dépense a bien eu lieu (D-07)"),
        ("Montant négatif", montants_negatifs, ["montant_fcfa", "sens"], "Corriger : valeur absolue",
         "Le sens est déjà donné par la colonne `sens` (D-05)"),
        ("Date au format JJ/MM/AAAA", dates_format_francais, ["date_heure"], "Corriger : format unique",
         "Date valide, seulement écrite autrement (D-04)"),
        ("Écriture incohérente de `source`", lambda t: ecritures_inconnues(t, "source", SOURCES), ["source"],
         "Corriger : 4 valeurs officielles", "« WAVE  », « OM », « banque » et « especes » sont sans ambiguïté (D-03)"),
        ("Libellé manquant", lambda t: valeurs_manquantes(t, "libelle"), ["type_operation", "categorie"],
         "Exclure de l'entraînement, conserver pour la prévision",
         "Pas de texte à apprendre, mais montant et catégorie restent utiles (D-08)"),
        ("Identifiant en double, contenu différent", identifiants_en_conflit, ["libelle"], "", ""),
        ("Même contenu sous un autre identifiant", doublons_autre_identifiant, ["libelle"], "", ""),
        ("Écriture incohérente de `type_operation`",
         lambda t: ecritures_inconnues(t, "type_operation", list(SENS_PAR_TYPE)), ["type_operation"], "", ""),
        ("Écriture incohérente de `sens`",
         lambda t: ecritures_inconnues(t, "sens", ["debit", "credit"]), ["sens"], "", ""),
        ("Code absent de `categories.csv`",
         lambda t: ecritures_inconnues(t, "categorie", codes), ["categorie"], "", ""),
        ("Montant non numérique", montants_non_numeriques, ["montant_fcfa"], "", ""),
        ("Montant nul", montants_nuls, ["montant_fcfa"], "", ""),
        ("Montant non entier", montants_non_entiers, ["montant_fcfa"], "", ""),
        ("Date illisible", dates_illisibles, ["date_heure"], "", ""),
        ("Date hors de juillet 2024 à juin 2026", dates_hors_periode, ["date_heure"], "", ""),
        ("Opération antérieure à l'inscription", lambda t: dates_avant_inscription(t, utilisateurs),
         ["date_heure"], "", ""),
        ("Sens contraire au type d'opération", sens_incoherents, ["type_operation", "sens"], "", ""),
        ("`user_id` absent de `utilisateurs.csv`", lambda t: utilisateurs_inconnus(t, utilisateurs),
         ["user_id"], "", ""),
    ]
    for colonne in ["transaction_id", "user_id", "date_heure", "source", "type_operation", "montant_fcfa", "sens"]:
        controles.append((f"`{colonne}` manquant", lambda t, c=colonne: valeurs_manquantes(t, c), [colonne], "", ""))

    # Ces contrôles ont besoin de la catégorie, absente du test
    sans_test = {"Montant 100 fois trop grand", "Catégorie impossible pour le type d'opération",
                 "Catégorie contraire à presque toutes les lignes de même libellé",
                 "Loyer chez un utilisateur hébergé", "Catégorie manquante", "Code absent de `categories.csv`"}
    uniques = train.drop_duplicates()
    resultats = []
    for nom, controle, colonnes, proposition, pourquoi in controles:
        lignes = controle(train)
        resultats.append({
            "nom": nom, "lignes": lignes, "colonnes": colonnes,
            "uniques": len(controle(uniques)),
            "test": None if nom in sans_test else len(controle(test)),
            "proposition": proposition, "pourquoi": pourquoi,
        })
    return resultats


def controler_autres(train, utilisateurs, budgets, corrections, categories):
    """Même principe pour les fichiers annexes : (anomalie, fichier, lignes, colonnes, proposition, pourquoi)."""
    depenses = categories.loc[categories["type"] == "depense", "code"].tolist()
    return [
        ("`categorie_initiale` différente de celle du train", "corrections_utilisateurs",
         categories_initiales_differentes(corrections, train), ["libelle", "categorie_initiale", "categorie"],
         "Corriger le train avec `categorie_initiale`", "La correction donne la vraie catégorie de départ (D-09)"),
        ("Catégorie vide dans le train, connue par la correction", "corrections_utilisateurs",
         corrections_completant(corrections, train, "categorie", "categorie_initiale"),
         ["libelle", "categorie_initiale"], "Corriger : reprendre `categorie_initiale`",
         "Valeur certaine, rien à deviner (D-07)"),
        ("Libellé vide dans le train, connu par la correction", "corrections_utilisateurs",
         corrections_completant(corrections, train, "libelle_train", "libelle"), ["libelle"],
         "Corriger : reprendre le libellé", "Valeur certaine, rien à deviner (D-08)"),
        ("Correction sans transaction, ou d'un autre utilisateur", "corrections_utilisateurs",
         corrections_orphelines(corrections, train), ["user_id"], "", ""),
        ("Correction antérieure à l'opération", "corrections_utilisateurs",
         corrections_avant_operation(corrections, train), ["date_correction"], "", ""),
        ("Transaction corrigée deux fois", "corrections_utilisateurs",
         cles_en_double(corrections, ["transaction_id"]), ["user_id"], "", ""),
        ("Correction qui ne change rien", "corrections_utilisateurs",
         corrections[corrections["categorie_initiale"] == corrections["categorie_corrigee"]],
         ["categorie_initiale"], "", ""),
        ("Utilisateur en double", "utilisateurs", cles_en_double(utilisateurs, ["user_id"]), ["user_id"], "", ""),
        ("Champ manquant", "utilisateurs",
         utilisateurs[(utilisateurs == "").any(axis=1)], ["user_id"], "", ""),
        ("Âge hors de 18 à 100 ans", "utilisateurs", ages_hors_bornes(utilisateurs), ["age"], "", ""),
        ("Revenu non numérique, nul ou négatif", "utilisateurs",
         utilisateurs[~(en_nombre(utilisateurs["revenu_mensuel_fcfa"]) > 0)], ["revenu_mensuel_fcfa"], "", ""),
        ("Deux plafonds pour le même couple utilisateur, catégorie", "budgets",
         cles_en_double(budgets, ["user_id", "categorie"]), ["categorie"], "", ""),
        ("Plafond non numérique, nul ou négatif", "budgets",
         budgets[~(en_nombre(budgets["plafond_mensuel_fcfa"]) > 0)], ["plafond_mensuel_fcfa"], "", ""),
        ("Catégorie qui n'est pas une dépense", "budgets",
         ecritures_inconnues(budgets, "categorie", depenses), ["categorie"], "", ""),
        ("Utilisateur inconnu", "budgets", utilisateurs_inconnus(budgets, utilisateurs), ["user_id"], "", ""),
    ]


def ecrire_tableau(resultats, autres):
    """Lignes du tableau des anomalies, et liste des contrôles qui n'ont rien trouvé."""
    tableau, absentes = [], []
    for r in resultats:
        if len(r["lignes"]) == 0 and not r["test"]:
            absentes.append(f"- {r['nom']} (transactions)")
            continue
        test = "sans objet" if r["test"] is None else nombre(r["test"])
        compte = f"{nombre(len(r['lignes']))} ({nombre(r['uniques'])} hors copies ; test : {test})"
        tableau.append(f"| {r['nom']} | transactions_train | {compte} | {exemple(r['lignes'], r['colonnes'])} "
                       f"| {r['proposition']} | {r['pourquoi']} |")
    for nom, fichier, lignes, colonnes, proposition, pourquoi in autres:
        if len(lignes) == 0:
            absentes.append(f"- {nom} ({fichier})")
            continue
        tableau.append(f"| {nom} | {fichier} | {nombre(len(lignes))} | {exemple(lignes, colonnes)} "
                       f"| {proposition} | {pourquoi} |")
    return tableau, absentes


def preuve_facteur_100(uniques, utilisateurs, categories):
    """Le salaire viré est normalement égal au revenu déclaré : il révèle le facteur d'erreur."""
    salaires = uniques[uniques["type_operation"] == "virement_recu"]
    revenu = en_nombre(salaires["user_id"].map(utilisateurs.set_index("user_id")["revenu_mensuel_fcfa"]))
    rapport = (en_nombre(salaires["montant_fcfa"]).abs() / revenu).round(2)

    codes = categories.loc[categories["type"] == "depense", "code"]
    depenses = uniques[uniques["categorie"].isin(codes) & (uniques["sens"] == "debit")]
    montants = en_nombre(depenses["montant_fcfa"]).abs()
    extremes = montants_extremes(uniques)
    poids = montants[montants.index.isin(extremes.index)].sum() / montants.sum()
    return (f"- **Facteur 100.** Sur {nombre(len(salaires))} salaires virés, {nombre((rapport == 1).sum())} sont égaux "
            f"au revenu déclaré et {(rapport == 100).sum()} valent exactement 100 fois ce revenu. Les montants signalés "
            f"pèsent {pourcent(poids)} des dépenses pour {pourcent(len(extremes) / len(uniques), 2)} des lignes.")


def preuve_etiquettes(uniques, utilisateurs, corrections):
    """Taux d'étiquettes fausses, mesuré de deux façons indépendantes, puis fiabilité de la règle majoritaire."""
    jointes = joindre_transactions(corrections, uniques)
    etiquetees = (jointes["categorie"].fillna("") != "").sum()
    differentes = categories_initiales_differentes(corrections, uniques)

    un_seul_choix = [type_ for type_, cats in CATEGORIES_PAR_TYPE.items() if len(cats) == 1]
    evidentes = uniques[uniques["type_operation"].isin(un_seul_choix) & (uniques["categorie"] != "")]
    fausses = len(categories_incompatibles(evidentes))

    minoritaires = categories_minoritaires(uniques)
    suspectes = (set(categories_incompatibles(uniques).index) | set(minoritaires.index)
                 | set(loyers_des_heberges(uniques, utilisateurs).index))
    verifiables = minoritaires["transaction_id"].isin(corrections["transaction_id"]).sum()
    confirmees = minoritaires["transaction_id"].isin(differentes["transaction_id"]).sum()
    return (f"- **Étiquettes fausses.** {len(differentes)} des {nombre(etiquetees)} corrections étiquetées contredisent le "
            f"train ({pourcent(len(differentes) / etiquetees)}). Pour les types qui n'admettent qu'une catégorie, l'erreur est "
            f"aussi de {pourcent(fausses / len(evidentes))} ({nombre(fausses)} sur {nombre(len(evidentes))}). Les contrôles "
            f"repèrent {nombre(len(suspectes))} lignes distinctes ; d'autres restent invisibles quand le libellé est ambigu. "
            f"Fiabilité de la règle du libellé : {confirmees} erreurs confirmées sur {verifiables} lignes vérifiables par une correction.")


def preuve_dates(train):
    """Le jour vient en premier : aucun « mois » supérieur à 12, et l'ordre des identifiants est respecté."""
    francaises = dates_format_francais(train)["date_heure"]
    jours = (francaises.str[:2].astype(int) > 12).sum()
    mois = (francaises.str[3:5].astype(int) > 12).sum()
    # À la minute près, car le format JJ/MM ne donne pas les secondes
    ordre = lire_dates(train.sort_values("transaction_id")["date_heure"]).dt.floor("min")
    reculs = (ordre.diff() < pd.Timedelta(0)).sum()
    return (f"- **Dates JJ/MM.** {nombre(jours)} dates ont un premier nombre supérieur à 12, {mois} un second : le jour vient "
            f"bien d'abord. Lues ainsi, les dates suivent l'ordre des identifiants ({reculs} retour en arrière).")


def ecrire_variantes(train, test):
    """Compte les variantes de libellés, sur le train et sur le test."""
    mesures = [
        ("Tout en majuscules", lambda t: t["libelle"].str.isupper().sum()),
        ("Mot abrégé (« marc. »)", lambda t: len(libelles_abreges(t))),
        ("Mot rare, faute de frappe probable (estimation)", lambda t: len(libelles_mot_rare(t, train))),
        ("Espace en trop", lambda t: len(libelles_espaces(t))),
        ("Libellés distincts", lambda t: t["libelle"].nunique()),
        ("Libellés distincts sans casse, accents ni chiffres", lambda t: normaliser_colonne(t["libelle"]).nunique()),
    ]
    return [f"| {nom} | {nombre(mesure(train))} | {nombre(mesure(test))} |" for nom, mesure in mesures]


def ecrire_rapport(train, test, utilisateurs, budgets, corrections, categories):
    """Assemble le document Markdown ; chaque chiffre vient d'un contrôle."""
    uniques = train.drop_duplicates()
    resultats = controler_transactions(train, test, utilisateurs, categories)
    autres = controler_autres(train, utilisateurs, budgets, corrections, categories)
    tableau, absentes = ecrire_tableau(resultats, autres)
    touchees = set().union(*(r["lignes"].index for r in resultats))

    return "\n".join([
        "# Audit des anomalies",
        "",
        "> Fichier généré par `python -m ml.audit` : ne pas le modifier à la main.",
        "> Aucune donnée n'a été modifiée. Les propositions attendent la validation de Saliou (`docs/decisions.md`).",
        "",
        f"Train : {nombre(len(train))} lignes, dont {nombre(len(uniques))} distinctes. Test : {nombre(len(test))} lignes. "
        f"Lignes du train touchées par au moins une anomalie : {nombre(len(touchees))} "
        f"({pourcent(len(touchees) / len(train))}).",
        "",
        "## Anomalies trouvées, de la plus gênante à la moins gênante",
        "",
        "| Anomalie | Fichier | Lignes | Exemple | Proposition (corriger, exclure, conserver) | Pourquoi |",
        "|---|---|---|---|---|---|",
        *tableau,
        "",
        "« Hors copies » : ce qui reste une fois les copies exclues. Une ligne peut avoir plusieurs anomalies. "
        "« Sans objet » : le contrôle a besoin de la catégorie, absente du test.",
        "",
        "## Ce qui appuie ces propositions",
        "",
        preuve_facteur_100(uniques, utilisateurs, categories),
        preuve_etiquettes(uniques, utilisateurs, corrections),
        preuve_dates(train),
        "",
        "## Variantes de libellés : à normaliser, jamais à supprimer",
        "",
        "| Variante | Train | Test |",
        "|---|---|---|",
        *ecrire_variantes(train, test),
        "",
        "Aucune ligne du test ne sera supprimée : les prédictions sont obligatoires pour toutes.",
        "",
        "## Contrôles sans anomalie",
        "",
        *absentes,
        "",
    ])


def main():
    fichiers = ["transactions_train.csv", "transactions_test.csv", "utilisateurs.csv",
                "budgets.csv", "corrections_utilisateurs.csv", "categories.csv"]
    texte = ecrire_rapport(*[charger(f) for f in fichiers])
    sortie = config.DOCS / "audit_anomalies.md"
    sortie.write_text(texte, encoding="utf-8", newline="\n")
    print(f"Rapport écrit : {sortie.relative_to(config.RACINE)}")


if __name__ == "__main__":
    main()
