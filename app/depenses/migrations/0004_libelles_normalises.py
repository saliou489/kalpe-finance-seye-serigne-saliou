"""Recalcule les libellés normalisés déjà enregistrés : D-16 garde désormais les petits numéros.

Sans cela, « Groupe Kane 3 » serait « groupe kane » dans les anciennes lignes et « groupe kane 3 » dans les nouvelles.
"""

from django.db import migrations

from ml.libelles import normaliser_libelle

LIBELLE_MAX = 255
LIGNES_PAR_LOT = 1000


def recalculer(apps, schema_editor):
    Transaction = apps.get_model("depenses", "Transaction")
    Correction = apps.get_model("depenses", "Correction")
    enregistrer_les_changements(Transaction, Transaction.objects.iterator(), lambda t: t.libelle)
    # Une correction ne garde pas le libellé brut : il est dans sa transaction
    enregistrer_les_changements(Correction, Correction.objects.select_related("transaction").iterator(),
                                lambda c: c.transaction.libelle)


def enregistrer_les_changements(modele, lignes, libelle_brut):
    changees = []
    for ligne in lignes:
        nouveau = normaliser_libelle(libelle_brut(ligne))[:LIBELLE_MAX]
        if ligne.libelle_normalise != nouveau:
            ligne.libelle_normalise = nouveau
            changees.append(ligne)
    modele.objects.bulk_update(changees, ["libelle_normalise"], batch_size=LIGNES_PAR_LOT)


class Migration(migrations.Migration):
    dependencies = [("depenses", "0003_cle_doublon_300")]

    # Retour en arrière sans effet : l'ancienne écriture se recalcule, elle n'est pas perdue
    operations = [migrations.RunPython(recalculer, migrations.RunPython.noop)]
