"""Modèle de catégorisation (D-17) : une seule chaîne, du libellé brut à la catégorie et à son score.

Le même objet sert à l'évaluation, à l'entraînement et à l'application : il refait toujours la même préparation.
"""

import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import SGDClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder

from ml import config
from ml.libelles import normaliser_libelle

COLONNES = ["libelle", "montant_fcfa", "sens"]


def tranches_de_montant(montants):
    """Tranches logarithmiques : passer de 500 à 1 000 FCFA compte autant que de 50 000 à 100 000."""
    return np.floor(config.TRANCHES_PAR_DOUBLEMENT * np.log2(montants)).astype(int)


def creer_modele(normaliser=normaliser_libelle, avec_type=False, alpha=config.ALPHA, poids=config.POIDS_HORS_TEXTE):
    """Chaîne prête à entraîner. Les paramètres ne servent qu'aux comparaisons de ml/evaluer.py."""
    # « ignore » : une valeur jamais vue à l'entraînement ne doit pas faire échouer un import
    tranches = Pipeline([("tranches", FunctionTransformer(tranches_de_montant)),
                         ("cases", OneHotEncoder(handle_unknown="ignore"))])
    colonnes = [
        # Morceaux de 2 à 5 lettres : « resaurant » garde presque tous les morceaux de « restaurant »
        ("morceaux", TfidfVectorizer(preprocessor=normaliser, analyzer="char_wb", ngram_range=(2, 5),
                                     min_df=config.MIN_LIBELLES), "libelle"),
        # Mots entiers, chiffres compris : « groupe kane 3 » n'est pas « groupe kane » (D-16)
        ("mots", TfidfVectorizer(preprocessor=normaliser, token_pattern=r"\b\w+\b", ngram_range=(1, 3),
                                 min_df=config.MIN_LIBELLES), "libelle"),
        ("montant", tranches, ["montant_fcfa"]),
        ("sens", OneHotEncoder(handle_unknown="ignore"), ["sens"]),
    ]
    if avec_type:
        colonnes.append(("type", OneHotEncoder(handle_unknown="ignore"), ["type_operation"]))
    preparation = ColumnTransformer(colonnes, transformer_weights={"montant": poids, "sens": poids, "type": poids})
    # Régression logistique apprise ligne par ligne : bien plus rapide que la version classique sur 400 000 lignes.
    # average : la moyenne des étapes de calcul est plus stable que la dernière. tol=None : toujours 12 passages
    classifieur = SGDClassifier(loss="log_loss", alpha=alpha, average=True, max_iter=config.PASSAGES, tol=None,
                                random_state=config.GRAINE)
    return Pipeline([("preparation", preparation), ("classifieur", classifieur)])


def predire(modele, t):
    """Catégorie la plus probable de chaque ligne, et sa probabilité : c'est le score de confiance."""
    probabilites = modele.predict_proba(t)
    return modele.classes_[probabilites.argmax(axis=1)], probabilites.max(axis=1)
