"""Choix de la catégorie d'une opération. Un seul endroit décide, à l'import comme au démarrage (EF5)."""

import logging
from functools import lru_cache

from depenses.corrections import memoire_de
from depenses.models import Transaction
from ml import config

journal = logging.getLogger(__name__)


class ModeleIndisponible(Exception):
    """Le fichier du modèle est absent ou inutilisable. Le message dit quoi faire."""


# Une fois par processus : lire le fichier à chaque import ferait attendre l'utilisateur.
# Un échec n'est pas gardé en mémoire : remettre le fichier suffit, sans redémarrer
@lru_cache(maxsize=1)
def charger_modele():
    if not config.MODELE.is_file():
        raise ModeleIndisponible(f"{config.MODELE} est absent. Le récupérer avec git checkout -- modeles/.")
    try:
        import joblib

        modele = joblib.load(config.MODELE)
        # Un fichier d'une autre version de scikit-learn peut s'ouvrir puis échouer au premier calcul : essayer ici
        _predire(modele, [Transaction(libelle="Essai", montant_fcfa=1000, sens="debit")])
    except Exception as erreur:  # un fichier abîmé peut lever presque n'importe quelle erreur
        raise ModeleIndisponible(f"{config.MODELE} est illisible ({type(erreur).__name__}). "
                                 "Vérifier qu'il est complet et que requirements.txt est installé.") from erreur
    return modele


def modele_ou_rien():
    """Le modèle, ou None avec une explication dans le terminal : son absence ne doit rien bloquer."""
    try:
        return charger_modele()
    except ModeleIndisponible as erreur:
        journal.error("Catégorisation arrêtée, les opérations importées restent « Non classée ». %s "
                      "Relancer ensuite avec docker compose up --build : elles seront classées au démarrage.", erreur)
        return None


def _predire(modele, transactions):
    # Importés ici : scikit-learn est long à charger, et migrate ou creer_demo n'en ont pas besoin
    import pandas as pd

    from ml import categorisation

    # Le libellé brut, comme à l'entraînement : c'est le modèle qui le normalise
    tableau = pd.DataFrame([(t.libelle, t.montant_fcfa, t.sens) for t in transactions],
                           columns=categorisation.COLONNES)
    return categorisation.predire(modele, tableau)


def appliquer_corrections(transactions):
    """Classe les opérations des commerces déjà corrigés par leur propriétaire, et rend les autres."""
    memoires = {u: memoire_de(u) for u in {t.utilisateur_id for t in transactions}}
    restantes = []
    for t in transactions:
        correction = memoires[t.utilisateur_id].chercher(t.libelle, t.sens)
        if correction:
            t.classer_par_correction(correction.categorie_corrigee_id)
        else:
            restantes.append(t)
    return restantes


def classer(transactions):
    """Remplit catégorie, score et origine de chaque transaction, sans rien enregistrer.

    Les corrections de l'utilisateur passent avant le modèle (EF6) : pas besoin de le réentraîner.
    Rend False si le modèle est indisponible : les opérations qu'il devait classer restent « Non classée ».
    """
    restantes = appliquer_corrections(transactions)
    if not restantes:
        return True
    modele = modele_ou_rien()
    if modele is None:
        return False
    for t, categorie, score in zip(restantes, *_predire(modele, restantes), strict=True):
        t.categorie_id, t.score_confiance = str(categorie), float(score)  # types de numpy, inconnus de PostgreSQL
        t.origine_categorie = Transaction.Origine.MODELE
    return True
