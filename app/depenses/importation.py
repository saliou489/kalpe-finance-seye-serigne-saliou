"""Enregistrement d'un relevé dans la base : tout le fichier ou rien, sans doublon."""

from django.conf import settings
from django.db import transaction

from depenses.classement import classer
from depenses.models import Import, LigneRejetee, Transaction
from depenses.releves import LIBELLE_MAX, cles_doublon, lire_releve
from ml.libelles import normaliser_libelle


def importer_releve(utilisateur, nom_fichier, contenu):
    """Importe les octets d'un relevé et rend son bilan. Lève FichierRefuse avant toute écriture."""
    releve = lire_releve(contenu)
    with transaction.atomic():
        bilan = Import.objects.create(
            utilisateur=utilisateur, source=releve.source, nom_fichier=nom_fichier, nb_rejetees=len(releve.rejets)
        )
        transactions = [
            Transaction(
                utilisateur=utilisateur,
                import_releve=bilan,
                source=releve.source,
                reference_origine=o.reference,
                cle_doublon=cle,
                date_heure=o.date_heure,
                libelle=o.libelle,
                # Retirer les accents peut allonger un caractère rare : rester dans la taille de la colonne
                libelle_normalise=normaliser_libelle(o.libelle)[:LIBELLE_MAX],
                type_operation=o.type_operation,
                montant_fcfa=o.montant_fcfa,
                sens=o.sens,
            )
            for o, cle in zip(releve.operations, cles_doublon(releve), strict=True)
        ]
        # Un doublon est classé pour rien, mais PostgreSQL l'écarte : l'opération déjà en base ne change pas
        classer(transactions)
        # Toujours dans le même ordre : deux imports simultanés s'attendent au lieu de se bloquer l'un l'autre
        transactions.sort(key=lambda t: t.cle_doublon)
        # ignore_conflicts : PostgreSQL écarte lui-même les doublons, du fichier comme de la base
        Transaction.objects.bulk_create(transactions, batch_size=settings.LIGNES_PAR_LOT, ignore_conflicts=True)
        LigneRejetee.objects.bulk_create(
            [LigneRejetee(import_releve=bilan, numero_ligne=r.numero_ligne, contenu=r.contenu, motif=r.motif)
             for r in releve.rejets],
            batch_size=settings.LIGNES_PAR_LOT,
        )
        # Compter ce qui est vraiment entré : exact même si un autre import passait au même moment
        bilan.nb_ajoutees = Transaction.objects.pour(utilisateur).filter(import_releve=bilan).count()
        bilan.nb_doublons = len(transactions) - bilan.nb_ajoutees
        bilan.save(update_fields=["nb_ajoutees", "nb_doublons"])
    return bilan
