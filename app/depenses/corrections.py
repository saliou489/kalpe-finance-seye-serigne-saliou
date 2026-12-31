"""Correction apprise dans l'application (EF6). La règle qui reconnaît un commerce est dans ml/preferences.py."""

from django.db import transaction
from django.db.models import Q

from depenses.models import Correction, Transaction
from ml.preferences import Memoire, lire_commerce


def memoire_de(utilisateur):
    """Préférences d'un seul utilisateur, relues à chaque fois : une correction agit donc tout de suite."""
    retenues = Correction.objects.pour(utilisateur).filter(retenue=True).select_related("transaction")
    # L'identifiant départage deux corrections de même date
    return Memoire((c.transaction.libelle, c, c.transaction.sens) for c in retenues.order_by("date_correction", "id"))


@transaction.atomic
def corriger(operation, categorie):
    """Donne à l'opération la catégorie choisie et la retient pour son commerce. Rend la correction.

    Confirmer la catégorie du modèle passe aussi par ici : c'est une préférence comme une autre.
    L'appelant a déjà vérifié que l'opération appartient à l'utilisateur.
    """
    correction = Correction(
        utilisateur_id=operation.utilisateur_id,
        transaction=operation,
        libelle_normalise=operation.libelle_normalise,
        categorie_initiale_id=operation.categorie_id,
        categorie_corrigee=categorie,
        # « Envoi », seul, ne désigne personne : corriger celui-ci ne dit rien des autres
        retenue=lire_commerce(operation.libelle) is not None,
    )
    # La plus récente gagne : elle remplace les préférences du même commerce
    nouvelle = Memoire([(operation.libelle, correction, operation.sens)])
    for ancienne in Correction.objects.pour(operation.utilisateur_id).filter(retenue=True).select_related("transaction"):
        if nouvelle.chercher(ancienne.transaction.libelle, ancienne.transaction.sens):
            oublier(ancienne)
    correction.save()
    operation.classer_par_correction(categorie.pk)
    operation.save(update_fields=["categorie", "score_confiance", "origine_categorie"])
    return correction


def operations_a_changer(correction):
    """Opérations déjà importées du même commerce, dans une autre catégorie. Rien n'est modifié ici (D-21)."""
    # correction=None : une opération corrigée à la main garde le choix de l'utilisateur
    autres = (Transaction.objects.pour(correction.utilisateur_id).filter(correction=None)
              .exclude(categorie=correction.categorie_corrigee_id).select_related("categorie"))
    memoire = memoire_de(correction.utilisateur_id)
    # Même réponse qu'à un import : une autre préférence, plus ressemblante, peut l'emporter
    return [t for t in autres if memoire.chercher(t.libelle, t.sens) == correction]


@transaction.atomic
def changer_operations(correction, identifiants):
    """Change les opérations cochées, si elles font bien partie de la proposition. Rend leur nombre."""
    acceptees = [t for t in operations_a_changer(correction) if str(t.id) in set(identifiants)]
    for t in acceptees:
        t.classer_par_correction(correction.categorie_corrigee_id)
    Transaction.objects.bulk_update(acceptees, ["categorie", "score_confiance", "origine_categorie"])
    return len(acceptees)


def oublier(correction):
    """La préférence ne s'applique plus aux opérations suivantes ; celles déjà classées ne changent pas."""
    correction.retenue = False
    correction.save(update_fields=["retenue"])


@transaction.atomic
def annuler_oubli(correction):
    """Retient de nouveau une correction oubliée. Rend faux, sans rien changer, si elle ne doit plus s'appliquer."""
    if correction.retenue:
        return True  # « Annuler » touché deux fois
    operation = correction.transaction
    if lire_commerce(operation.libelle) is None:
        return False  # jamais retenue : son libellé ne désigne personne
    # Une correction plus récente du même commerce, même oubliée depuis, est le dernier choix de l'utilisateur
    suivantes = Correction.objects.pour(correction.utilisateur_id).filter(
        Q(date_correction__gt=correction.date_correction) | Q(date_correction=correction.date_correction, id__gt=correction.id))
    if any(Memoire([(s.transaction.libelle, s, s.transaction.sens)]).chercher(operation.libelle, operation.sens)
           for s in suivantes.select_related("transaction")):
        return False
    correction.retenue = True
    correction.save(update_fields=["retenue"])
    return True
