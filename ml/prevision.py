"""Prévision du mois suivant (D-25, D-26). Ces fonctions servent à l'évaluation, au fichier noté et à l'application.

Une « table » a une colonne par mois et une ligne par catégorie, ou par utilisateur et catégorie. Zéros compris.
Un « effet » dit si un mois est cher pour une catégorie : 1,5 veut dire 50 % de plus que son mois médian.
"""

import numpy as np
import pandas as pd

TOTAL = "TOTAL"  # ligne ajoutée aux 12 catégories : le total du mois est prévu à part (D-26)


# --- Table et effets --------------------------------------------------------

def construire_table(depenses, lignes, mois):
    """Dépense de chaque mois. Un mois sans dépense vaut 0 : l'oublier ferait passer une dépense rare pour régulière."""
    sommes = depenses.groupby([*lignes.names, "mois"])["montant_fcfa"].sum()
    return sommes.unstack("mois").reindex(index=lignes, columns=mois).fillna(0).astype(float)


def effets_de_mois(table):
    """Total de chaque catégorie, tous utilisateurs réunis, rapporté à son mois médian."""
    totaux = table.groupby(level="categorie").sum()
    effets = totaux.div(totaux.median(axis=1), axis=0)
    # Sans dépense, l'effet est inconnu : 1 ne change rien, alors que 0 donnerait une division impossible
    return effets.where(np.isfinite(effets) & (effets > 0), 1.0)


def effets_moyens(effets):
    """Effet moyen de janvier (1) à décembre (12), sur toutes les années connues."""
    return effets.T.groupby(effets.columns.month).mean().T


def totaux_par_utilisateur(table):
    """Même forme qu'une table, avec une seule catégorie : TOTAL."""
    return pd.concat({TOTAL: table.groupby(level="user_id").sum()}, names=["categorie"])


# --- Prévision --------------------------------------------------------------

def prevoir(table, effets_passes, effet_prevu):
    """Méthode retenue (D-25) : retirer l'effet de chaque mois passé, prendre la médiane, remettre l'effet du mois prévu."""
    codes = table.index.get_level_values("categorie")
    sans_effet = table / effets_passes.loc[codes].to_numpy()
    return sans_effet.median(axis=1) * effet_prevu.loc[codes].to_numpy()


def methode_retenue(passe, mois):
    """Effets appris sur `passe` seulement. Un mois de l'année jamais vu garde un effet de 1."""
    effets = effets_de_mois(passe)
    neutre = pd.Series(1.0, index=effets.index)
    return prevoir(passe, effets, effets_moyens(effets).get(mois.month, neutre))


def prevoir_avec_calendrier(table, effets_annee, mois):
    """Pour l'application : un utilisateur seul ne suffit pas à calculer les effets, ils viennent du fichier versionné."""
    return prevoir(table, effets_annee[table.columns.month], effets_annee[mois.month])


METHODES = {
    "Moyenne des 3 derniers mois": lambda passe, mois: passe.iloc[:, -3:].mean(axis=1),
    "Moyenne de 12 mois": lambda passe, mois: passe.iloc[:, -12:].mean(axis=1),
    "Médiane de tout l'historique": lambda passe, mois: passe.median(axis=1),
    "Médiane et effet du mois (retenue)": methode_retenue,
}
RETENUE = "Médiane et effet du mois (retenue)"


def avant(table, mois):
    """Seul endroit où l'on coupe l'historique : une méthode ne reçoit jamais le mois à prévoir ni les suivants."""
    return table.loc[:, table.columns < mois]


def prevoir_mois(table, mois, methode=methode_retenue):
    return methode(avant(table, mois), mois)


def en_francs(prevision):
    """FCFA entiers, jamais négatifs."""
    return prevision.clip(lower=0).round().astype(int)


def prevoir_budget(table, effets_annee, mois):
    """Budget d'un seul utilisateur (D-26) : montant par catégorie, imprévus et total.

    Une dépense rare vaut 0 dans sa catégorie, mais compte dans le total des mois passés : l'écart est « Imprévus ».
    """
    total = pd.DataFrame([table.sum()], index=pd.Index([TOTAL], name="categorie"))
    prevus = en_francs(prevoir_avec_calendrier(pd.concat([table, total]), effets_annee, mois))
    par_categorie = prevus.drop(TOTAL)
    somme = int(par_categorie.sum())
    total_prevu = max(int(prevus[TOTAL]), somme)  # des imprévus négatifs n'auraient aucun sens
    return par_categorie, total_prevu - somme, total_prevu


# --- Mesure -----------------------------------------------------------------

def wape(reel, prevu):
    """Somme des écarts divisée par la somme des dépenses (cahier §6.3). 0 : parfait ; 1 : autant prévoir 0 partout."""
    return (reel - prevu).abs().sum() / reel.sum()


def biais(reel, prevu):
    """-0,20 : la prévision totale est trop basse de 20 %."""
    return prevu.sum() / reel.sum() - 1
