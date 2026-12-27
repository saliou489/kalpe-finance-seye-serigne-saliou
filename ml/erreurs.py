"""Outils de l'analyse d'erreurs : seule source des chiffres du notebook 02_categorisation.

Travaille sur data/propre/validation_croisee.csv, écrit par python -m ml.evaluer.
"""

import re

import pandas as pd

from ml import config
from ml.libelles import nommer_commerce

# Un envoi sans motif : « envoi » (numéro masqué) ou « transfert a fatou s. »
ENVOI_SANS_MOTIF = re.compile(r"envoi(?: \.)?|transfert a [\w-]+ \w\.?")
# Même nom, plusieurs activités : du carburant ou un repas à « Station Shop Baobab »
COMMERCE_MIXTE = re.compile(r"station shop|marketplace|grande surface teranga|hyper sahel")
# Le modèle est presque certain et pourtant « faux » : c'est plutôt l'étiquette qui est fausse
SCORE_PRESQUE_CERTAIN = 0.95

ENVOI, MIXTE = "Envoi sans motif", "Commerce à plusieurs activités"
ETIQUETTE, DEFORME = "Étiquette sans doute fausse", "Nom déformé ou peu connu"


def charger_validation():
    """Prédictions sur des utilisateurs jamais vus. Sans étiquette, une ligne ne peut être ni juste ni fausse."""
    v = pd.read_csv(config.VALIDATION, keep_default_na=False, encoding="utf-8")
    v = v[v["sans_regle"] != ""]
    return v.assign(commerce=nommer_commerce(v["libelle"]), juste=v["modele"] == v["sans_regle"])


def tirer_erreurs(v, nombre):
    """Tirage au hasard, graine fixée : les erreurs lues ne sont pas choisies."""
    return v[~v["juste"]].sample(nombre, random_state=config.GRAINE)


def decrire_groupe(lignes):
    """Taille, part des erreurs du groupe et vraies catégories les plus fréquentes."""
    parts = lignes["sans_regle"].value_counts(normalize=True).head(3)
    return {"lignes": len(lignes), "erreurs": int((~lignes["juste"]).sum()), "bonnes réponses": lignes["juste"].mean(),
            "score moyen": lignes["score"].mean(),
            "vraies catégories": ", ".join(f"{code} {100 * part:.0f} %" for code, part in parts.items())}


def envois_sans_motif(v):
    return v[v["commerce"].str.fullmatch(ENVOI_SANS_MOTIF)]


def commerce(v, nom):
    return v[v["commerce"] == nom]


def grouper_causes(v):
    """Cause probable de chaque erreur, par des règles simples ; la première qui convient gagne.

    Estimation : « Evnoi 70*****83 », avec sa faute, compte comme nom déformé et non comme envoi sans motif.
    """
    e = v[~v["juste"]]
    cause = pd.Series(DEFORME, index=e.index)
    cause = cause.mask(e["score"] >= SCORE_PRESQUE_CERTAIN, ETIQUETTE)
    cause = cause.mask(e["commerce"].str.contains(COMMERCE_MIXTE), MIXTE)
    return cause.mask(e["commerce"].str.fullmatch(ENVOI_SANS_MOTIF), ENVOI)
