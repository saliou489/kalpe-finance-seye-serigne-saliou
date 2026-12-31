"""Libellés : une seule façon de les comparer, partagée par l'audit, le nettoyage et l'application."""

import re
import unicodedata
from functools import lru_cache

from ml import config

# Retirés : les téléphones masqués (« 78*****34 ») et les nombres de 3 chiffres ou plus (compteurs).
# Un numéro de 1 ou 2 chiffres reste : « Groupe Kane » et « Groupe Kane 3 » sont deux commerces (D-16)
NUMEROS_SANS_INTERET = re.compile(r"\d*\*[\d*]*|\d{3,}")

# Façon de payer, sans rapport avec le commerce : « CB Ets Thiam » et « Achat Ets Thiam » sont le même
FACON_DE_PAYER = re.compile(r"^(?:paiement marchand|paiement|achat|cb) ")


def sans_casse_ni_accents(texte):
    """« Éts THIAM » et « ets thiam » deviennent le même texte."""
    texte = unicodedata.normalize("NFKD", texte.lower())
    return "".join(c for c in texte if not unicodedata.combining(c))


# Les mêmes libellés reviennent souvent ; la limite protège la mémoire du serveur, qui tourne longtemps
@lru_cache(maxsize=config.LIBELLES_EN_CACHE)
def normaliser_libelle(libelle):
    """Retire casse, accents, grands numéros et espaces en trop, pour comparer deux écritures."""
    return " ".join(NUMEROS_SANS_INTERET.sub(" ", sans_casse_ni_accents(libelle)).split())


def normaliser_colonne(colonne):
    """Normalise chaque libellé distinct une seule fois : bien plus rapide."""
    return colonne.map({texte: normaliser_libelle(texte) for texte in colonne.unique()})


def nommer_commerce(colonne):
    """Libellé normalisé sans la façon de payer : « CB ETS THIAM » devient « ets thiam »."""
    return normaliser_colonne(colonne).str.replace(FACON_DE_PAYER, "", regex=True)


def apprendre_categories_majoritaires(t, min_lignes=config.LIBELLE_MIN_LIGNES, min_part=config.LIBELLE_MIN_PART):
    """Table libellé normalisé -> catégorie, pour les seuls libellés fréquents et presque toujours classés pareil."""
    connues = t[(t["categorie"] != "") & (t["libelle"] != "")]
    comptes = connues.groupby([normaliser_colonne(connues["libelle"]), "categorie"]).size()
    total = comptes.groupby(level=0).sum()
    maximum = comptes.groupby(level=0).max()
    dominante = comptes.groupby(level=0).idxmax().map(lambda cle: cle[1])
    return dominante[(total >= min_lignes) & (maximum / total >= min_part)]
