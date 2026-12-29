"""Classe les opérations encore sans catégorie. Lancée à chaque démarrage : elle ne touche pas aux autres."""

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from depenses.classement import classer
from depenses.models import Transaction


class Command(BaseCommand):
    help = "Classe les opérations sans catégorie, par exemple importées avant l'arrivée du modèle."

    def handle(self, *args, **options):
        total = 0
        while nombre := self.classer_un_lot():
            total += nombre
        self.stdout.write(f"Opérations classées : {total}. "
                          f"Encore sans catégorie : {Transaction.objects.filter(categorie=None).count()}.")

    @transaction.atomic
    def classer_un_lot(self):
        """Rend le nombre d'opérations classées : 0 quand il n'en reste plus, ou sans modèle."""
        # select_for_update : personne ne change ces lignes entre leur lecture et leur classement
        lot = list(Transaction.objects.filter(categorie=None).select_for_update()[:settings.LIGNES_PAR_LOT])
        complet = classer(lot)
        # Sans modèle, les corrections de l'utilisateur ont pu en classer une partie
        classees = [t for t in lot if t.categorie_id]
        Transaction.objects.bulk_update(classees, ["categorie", "score_confiance", "origine_categorie"])
        return len(classees) if complet else 0  # sans modèle, s'arrêter là : l'application reste utilisable
