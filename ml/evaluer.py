"""Mesure la baseline et le modèle sur des utilisateurs jamais vus, et écrit docs/evaluation_categorisation.md.

Lancement : python -m ml.evaluer (environ 15 minutes)
Dans chaque groupe, tout ce qui s'apprend (étape 5 du nettoyage, vocabulaire, modèle) l'est sans les
utilisateurs de validation. Le détail des prédictions va dans data/propre/, pour l'analyse d'erreurs.
"""

import re

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import GroupKFold

from ml import audit, categorisation, config, regles
from ml.audit import nombre, pourcent
from ml.entrainer import charger_test
from ml.libelles import apprendre_categories_majoritaires, nommer_commerce, normaliser_libelle
from ml.nettoyage import CATEGORIE_UNIQUE, etapes_finales, nettoyer

SANS_REGLE = pd.Series(dtype=str)  # aucune catégorie majoritaire : l'étape 5 ne change rien
COLONNES = categorisation.COLONNES + ["type_operation"]
BORNES_SCORE = [0, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99, 1]
ECART_TOLERE = 0.05  # entre le score annoncé et la part de bonnes réponses


def sans_petits_numeros(libelle):
    """L'ancienne règle D-10, seulement pour mesurer ce qu'apporte D-16."""
    return " ".join(re.sub(r"\d+", " ", normaliser_libelle(libelle)).split())


RETENU, NOUVEAUX = "Modèle retenu", "Commerces nouveaux, comme dans le test"

# nom -> (réglages, groupes où on l'essaie). Les réglages secondaires ne sont comparés que sur le premier groupe
VARIANTES = {
    RETENU: ({}, range(config.GROUPES)),
    NOUVEAUX: ({}, range(config.GROUPES)),
    "Sans les petits numéros (avant D-16)": ({"normaliser": sans_petits_numeros}, range(config.GROUPES)),
    "Avec le type d'opération": ({"avec_type": True}, range(config.GROUPES)),
    "Dix fois moins de frein (alpha 1e-7)": ({"alpha": config.ALPHA / 10}, range(1)),
    "Dix fois plus de frein (alpha 1e-5)": ({"alpha": config.ALPHA * 10}, range(1)),
    "Montant et sens à poids entier": ({"poids": 1.0}, range(1)),
}


# --- Découpage et étiquettes ------------------------------------------------

def decouper(t, groupes=config.GROUPES):
    """Paires (entraînement, validation) de positions ; un utilisateur n'est jamais des deux côtés."""
    return list(GroupKFold(groupes).split(t, groups=t["user_id"]))


def preparer_groupe(t, entrainement, validation, utilisateurs):
    """Étiquettes du groupe, sans fuite. `t` est le tableau d'avant l'étape 5 du nettoyage.

    La validation porte trois étiquettes : `sans_regle` (étape 5 sautée), `avec_regle` (étape 5 apprise sur
    les seuls utilisateurs d'entraînement) et `avant_retrait` (celles que l'étape 6 juge fausses y sont encore).
    Une étiquette vide n'est pas comptée.
    """
    majoritaires = apprendre_categories_majoritaires(t.iloc[entrainement])
    appris = etapes_finales(t.iloc[entrainement], majoritaires, utilisateurs)["final"]
    evalue = etapes_finales(t.iloc[validation], SANS_REGLE, utilisateurs)["final"]
    avec = etapes_finales(t.iloc[validation], majoritaires, utilisateurs)["final"]
    evalue = evalue.rename(columns={"categorie": "sans_regle"}).assign(
        avec_regle=avec["categorie"], avant_retrait=t["categorie"].iloc[validation])
    return appris[appris["apprentissage"]], evalue[evalue["libelle"] != ""]


def commerces_frequents(t):
    """Commerces d'au moins 10 paiements, variantes rares et noms mal écrits exclus."""
    comptes = nommer_commerce(t.loc[t["type_operation"] == "paiement_marchand", "libelle"]).value_counts()
    return comptes.index[comptes >= config.COMMERCE_MIN_LIGNES]


def part_commerces_nouveaux(train, test):
    """Part des commerces fréquents du test que le train n'a jamais vus. Aucune étiquette n'est utilisée."""
    return (~commerces_frequents(test).isin(set(nommer_commerce(train["libelle"])))).mean()


def commerce_le_plus_proche(noms, frequents):
    """Rattache chaque écriture au commerce fréquent qui partage le plus de morceaux : « gropue kane » → « groupe kane »."""
    morceaux = TfidfVectorizer(analyzer="char_wb", ngram_range=(1, 3)).fit(frequents)
    ecritures = noms.unique()
    ressemblance = morceaux.transform(ecritures) @ morceaux.transform(frequents).T
    return noms.map(dict(zip(ecritures, frequents[np.asarray(ressemblance.argmax(axis=1)).ravel()])))


def cacher_commerces(appris, part, graine):
    """Retire de l'entraînement une part des commerces, tirés au hasard : ils seront nouveaux à la validation.

    Toutes les écritures d'un commerce caché partent avec lui, sinon une faute de frappe le trahirait.
    """
    if part == 0:
        return appris
    paiements = appris[appris["type_operation"] == "paiement_marchand"]
    frequents = commerces_frequents(appris)
    caches = frequents.to_series().sample(frac=part, random_state=graine)
    proches = commerce_le_plus_proche(nommer_commerce(paiements["libelle"]), frequents)
    return appris.drop(paiements.index[proches.isin(caches)])


def predire_variante(appris, evalue, reglages, part_cachee=0, graine=config.GRAINE):
    appris = cacher_commerces(appris, part_cachee, graine)
    modele = categorisation.creer_modele(**reglages)
    modele.fit(appris[COLONNES], appris["categorie"])
    return categorisation.predire(modele, evalue[COLONNES])


# --- Mesures ----------------------------------------------------------------

def f1_macro(evalue, etiquettes, predites):
    """Moyenne des F1 des catégories : une catégorie rare compte autant qu'une fréquente."""
    connue = evalue[etiquettes] != ""
    return f1_score(evalue.loc[connue, etiquettes], evalue.loc[connue, predites], average="macro")


def scores_par_groupe(validation, etiquettes, predites):
    return pd.Series({g: f1_macro(v, etiquettes, predites) for g, v in validation.groupby("groupe")})


def f1_par_categorie(validation, etiquettes="sans_regle"):
    connue = validation[validation[etiquettes] != ""]
    codes = sorted(connue[etiquettes].unique())
    f1 = {nom: f1_score(connue[etiquettes], connue[nom], labels=codes, average=None) for nom in ["baseline", "modele"]}
    tableau = pd.DataFrame(f1, index=codes).assign(lignes=connue[etiquettes].value_counts())
    return tableau.sort_values("modele")


def fiabilite_du_score(validation, etiquettes="sans_regle"):
    """Par tranche de score : le score moyen annoncé, à comparer à la part de bonnes réponses."""
    connue = validation[validation[etiquettes] != ""]
    tranche = pd.cut(connue["score"], BORNES_SCORE, include_lowest=True)
    juste = connue["modele"] == connue[etiquettes]
    return pd.DataFrame({"score": connue["score"], "juste": juste}).groupby(tranche, observed=True).agg(
        lignes=("score", "size"), score=("score", "mean"), juste=("juste", "mean"))


# --- Évaluation -------------------------------------------------------------

def evaluer(t, utilisateurs, part_nouveaux):
    """Renvoie les prédictions de validation (une ligne par opération) et le F1 de chaque variante et groupe."""
    groupes = [preparer_groupe(t, *positions, utilisateurs) for positions in decouper(t)]
    essais = [(nom, g) for nom, (_, numeros) in VARIANTES.items() for g in numeros]
    # Un groupe par processus ; 5 à la fois, car chacun occupe environ 1,5 Go de mémoire
    resultats = Parallel(n_jobs=5)(
        delayed(predire_variante)(*groupes[g], VARIANTES[nom][0], part_nouveaux if nom == NOUVEAUX else 0,
                                  config.GRAINE + g) for nom, g in essais)
    resultats = dict(zip(essais, resultats, strict=True))

    comparaison = pd.DataFrame([
        {"variante": nom, "groupe": g + 1, "f1": f1_macro(groupes[g][1].assign(p=predites), "sans_regle", "p")}
        for (nom, g), (predites, _) in resultats.items()])
    validation = []
    for g, (_, evalue) in enumerate(groupes):
        (modele, score), (modele_nouveaux, score_nouveaux) = resultats[RETENU, g], resultats[NOUVEAUX, g]
        validation.append(evalue.assign(groupe=g + 1, baseline=regles.predire(evalue), modele=modele, score=score,
                                        modele_nouveaux=modele_nouveaux, score_nouveaux=score_nouveaux))
    return pd.concat(validation).sort_index(), comparaison


# --- Rapport ----------------------------------------------------------------

def decimal(valeur, chiffres=3):
    return f"{valeur:.{chiffres}f}".replace(".", ",")


def ecrire_scores(validation):
    colonnes = [(e, p) for e in ["sans_regle", "avec_regle"] for p in ["baseline", "modele"]]
    scores = pd.DataFrame({c: scores_par_groupe(validation, *c) for c in colonnes})
    lignes = [f"| Groupe {g} | {validation.loc[validation['groupe'] == g, 'user_id'].nunique()} | "
              + " | ".join(decimal(v) for v in ligne) + " |" for g, ligne in scores.iterrows()]
    return lignes + ["| **Moyenne** | | " + " | ".join(f"**{decimal(v)}**" for v in scores.mean()) + " |",
                     "| Écart type | | " + " | ".join(decimal(v) for v in scores.std()) + " |"]


def ecrire_comparaison(comparaison):
    """Chaque variante est comparée au modèle retenu sur les mêmes groupes, jamais sur d'autres."""
    f1 = comparaison.pivot(index="variante", columns="groupe", values="f1").loc[list(VARIANTES)]
    lignes = []
    for nom, scores in f1.iterrows():
        ecart = (scores - f1.loc[RETENU]).dropna()
        lignes.append(f"| {nom} | {len(ecart)} | {decimal(scores.mean(), 4)} | {ecart.mean():+.4f} |".replace(".", ","))
    return lignes


def ecrire_categories(validation):
    lignes = []
    for code, ligne in f1_par_categorie(validation).iterrows():
        deduite = "oui" if code in CATEGORIE_UNIQUE.values() else ""
        lignes.append(f"| {code} | {nombre(int(ligne['lignes']))} | {decimal(ligne['baseline'])} | "
                      f"{decimal(ligne['modele'])} | {deduite} |")
    return lignes


def ecrire_fiabilite(validation):
    sans, avec = fiabilite_du_score(validation), fiabilite_du_score(validation, "avec_regle")
    return [f"| {decimal(max(tranche.left, 0), 2)} à {decimal(tranche.right, 2)} | {nombre(int(ligne['lignes']))} | "
            f"{pourcent(ligne['score'])} | {pourcent(ligne['juste'])} | {pourcent(avec.loc[tranche, 'juste'])} |"
            for tranche, ligne in sans.iterrows()]


def juger_score(lignes, zone):
    """La phrase suit les chiffres : elle change toute seule si le modèle change."""
    annonce, juste = lignes["score"].mean(), (lignes["modele"] == lignes["sans_regle"]).mean()
    if abs(annonce - juste) <= ECART_TOLERE:
        verdict = "le score est fiable"
    else:
        verdict = "le score est **trop optimiste**" if annonce > juste else "le score est **trop prudent**"
    return (f"- {zone} : {pourcent(annonce)} annoncés en moyenne, {pourcent(juste)} de bonnes réponses sur "
            f"{nombre(len(lignes))} lignes ; {verdict}.")


def ecrire_commerces_nouveaux(validation, part_nouveaux):
    connue = validation[validation["sans_regle"] != ""]
    f1 = {nom: scores_par_groupe(validation, "sans_regle", nom).mean() for nom in ["baseline", "modele", "modele_nouveaux"]}
    juste = (connue["modele_nouveaux"] == connue["sans_regle"]).mean()
    return [
        "## Le test sera plus difficile que la validation",
        "",
        f"**{pourcent(part_nouveaux, 0)} des commerces fréquents du test n'existent pas dans le train.** La validation par "
        "utilisateur ne le montre pas : les utilisateurs du train fréquentent tous les mêmes commerces. On recommence donc "
        "en cachant à l'entraînement la même part de commerces, tirés au hasard, avec toutes leurs écritures.",
        "",
        "| | F1 macro moyen |",
        "|---|---|",
        f"| Baseline (elle ne connaît aucun commerce) | {decimal(f1['baseline'])} |",
        f"| Modèle, commerces tous connus | {decimal(f1['modele'])} |",
        f"| **Modèle, commerces nouveaux comme dans le test** | **{decimal(f1['modele_nouveaux'])}** |",
        "",
        f"C'est l'estimation la plus honnête de la note attendue. Le score de confiance est alors plus optimiste : "
        f"{pourcent(connue['score_nouveaux'].mean())} annoncés en moyenne, {pourcent(juste)} de bonnes réponses. "
        "Limite : la part de commerces cachés est la même, mais leur choix est un tirage au hasard.",
        "",
    ]


def etiquettes_retirees(validation):
    """Lignes dont l'étape 6 a vidé l'étiquette : elle est fausse, mais la bonne est inconnue."""
    return validation[(validation["sans_regle"] == "") & (validation["avant_retrait"] != "")]


def ecrire_etiquettes_retirees(validation):
    """Retirer des étiquettes peut flatter le score : on montre donc aussi ce qu'il vaut en les comptant."""
    retirees = etiquettes_retirees(validation)
    redonnees = int((retirees["modele"] == retirees["avant_retrait"]).sum())
    lignes = []
    for nom, predites in [("Modèle, commerces tous connus", "modele"),
                          ("Modèle, commerces nouveaux comme dans le test", "modele_nouveaux")]:
        sans, avec = [scores_par_groupe(validation, e, predites).mean() for e in ["sans_regle", "avant_retrait"]]
        lignes.append(f"| {nom} | {decimal(sans)} | {decimal(avec)} |")
    return [
        "## Étiquettes retirées de la validation",
        "",
        f"**{nombre(len(retirees))} étiquettes jugées fausses ne sont pas comptées** dans les autres "
        "scores de ce document : catégorie impossible pour le type d'opération, ou loyer payé par un hébergé. La bonne "
        f"catégorie est inconnue, donc on ne peut pas dire si le modèle a raison. Il redonne l'étiquette jugée fausse "
        f"{nombre(redonnees)} fois ; dans la colonne de droite, toutes les autres comptent comme des erreurs du modèle.",
        "",
        "| F1 macro moyen | Sans ces étiquettes | En les comptant |",
        "|---|---|---|",
        *lignes,
        "",
        "Si les réponses du test contiennent les mêmes erreurs, la note attendue est plutôt celle de droite.",
        "",
    ]


def ecrire_rapport(validation, comparaison, part_nouveaux):
    connue = validation[validation["sans_regle"] != ""]
    exactitude = {nom: accuracy_score(connue["sans_regle"], connue[nom]) for nom in ["baseline", "modele"]}
    deduites = ", ".join(sorted(set(CATEGORIE_UNIQUE.values())))
    return "\n".join([
        "# Évaluation de la catégorisation",
        "",
        "> Fichier généré par `python -m ml.evaluer` : ne pas le modifier à la main.",
        "",
        "## Méthode",
        "",
        f"- **GroupKFold à {config.GROUPES} groupes, par utilisateur** : chaque utilisateur du train est évalué une fois, "
        "par un modèle qui ne l'a jamais vu, comme dans le test.",
        "- **Pas de fuite** : dans chaque groupe, on repart des étiquettes d'avant l'étape 5 du nettoyage. Les catégories "
        "majoritaires par libellé, le vocabulaire et le modèle sont réappris sans les utilisateurs de validation.",
        "- **Deux jeux d'étiquettes de validation** : *sans* l'étape 5, et *avec* l'étape 5 apprise à l'entraînement.",
        f"- **{nombre(len(etiquettes_retirees(validation)))} étiquettes jugées fausses sont retirées** de la validation ; "
        "l'effet sur le score est mesuré plus bas.",
        f"- F1 macro : moyenne des F1 des {validation['modele'].nunique()} catégories, chacune comptant autant. "
        "C'est la mesure notée.",
        "- Les mots-clés de la baseline ont été choisis en lisant une partie du train : elle n'est donc pas désavantagée "
        "face au modèle.",
        "",
        "## Baseline et modèle",
        "",
        "| | Utilisateurs | Baseline, sans étape 5 | Modèle, sans étape 5 | Baseline, avec | Modèle, avec |",
        "|---|---|---|---|---|---|",
        *ecrire_scores(validation),
        "",
        "**Score mis en avant : sans l'étape 5.** Cette étape corrige les étiquettes avec les libellés, que le modèle lit "
        "aussi : corriger la validation ainsi peut l'avantager. Sans elle, quelques étiquettes restent fausses et comptent "
        "comme des erreurs du modèle : le score est donc plutôt sous-estimé.",
        "",
        f"Part de bonnes réponses, sans étape 5 : baseline {pourcent(exactitude['baseline'])}, "
        f"modèle {pourcent(exactitude['modele'])}.",
        "",
        *ecrire_commerces_nouveaux(validation, part_nouveaux),
        *ecrire_etiquettes_retirees(validation),
        "## Ce que change chaque choix",
        "",
        "Écart mesuré sur les mêmes groupes que le modèle retenu, étiquettes sans étape 5.",
        "",
        "| Variante | Groupes | F1 macro | Écart |",
        "|---|---|---|---|",
        *ecrire_comparaison(comparaison),
        "",
        "## F1 par catégorie, de la plus difficile à la plus facile",
        "",
        "| Catégorie | Lignes | Baseline | Modèle | Étiquette déduite du type |",
        "|---|---|---|---|---|",
        *ecrire_categories(validation),
        "",
        f"**À lire avec prudence** : {deduites} peuvent sembler parfaites parce que le nettoyage a déduit leur étiquette du "
        "type d'opération. Leurs étiquettes n'ont donc presque plus d'erreur, contrairement aux autres.",
        "",
        "## Score de confiance",
        "",
        "Si le score était une vraie probabilité, les colonnes « annoncé » et « bonnes réponses » seraient égales.",
        "",
        "| Score | Lignes | Annoncé en moyenne | Bonnes réponses, sans étape 5 | Bonnes réponses, avec |",
        "|---|---|---|---|---|",
        *ecrire_fiabilite(validation),
        "",
        juger_score(connue[connue["score"].between(0.85, 0.95)], "Autour de 0,9 (de 0,85 à 0,95)"),
        juger_score(connue[connue["score"] < config.SCORE_A_VERIFIER],
                    f"Sous {decimal(config.SCORE_A_VERIFIER, 1)}"),
        "",
    ])


def main():
    brut, corrections, utilisateurs = [audit.charger(f) for f in [
        "transactions_train.csv", "corrections_utilisateurs.csv", "utilisateurs.csv"]]
    t = nettoyer(brut, corrections, utilisateurs)["type"]
    part_nouveaux = part_commerces_nouveaux(t, charger_test())
    validation, comparaison = evaluer(t, utilisateurs, part_nouveaux)

    colonnes = ["transaction_id", "user_id", "groupe", "type_operation", "libelle", "montant_fcfa", "sens",
                "categorie_origine", "sans_regle", "avec_regle", "avant_retrait", "baseline", "modele", "score", "modele_nouveaux",
                "score_nouveaux"]
    validation[colonnes].to_csv(config.VALIDATION, index=False, encoding="utf-8")
    (config.DOCS / "evaluation_categorisation.md").write_text(
        ecrire_rapport(validation, comparaison, part_nouveaux), encoding="utf-8", newline="\n")
    print("Fichiers écrits : docs/evaluation_categorisation.md et data/propre/validation_croisee.csv")


if __name__ == "__main__":
    main()
