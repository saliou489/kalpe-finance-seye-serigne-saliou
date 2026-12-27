"""Crée les deux comptes de démonstration. Lancée à chaque démarrage, donc rejouable sans doublon."""

import os
from datetime import datetime

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from depenses.models import Source, Transaction
from ml.libelles import normaliser_libelle

# Opérations inventées : date, source, libellé, montant, sens, catégorie.
# Catégories posées à la main : ni score ni origine, car aucun modèle ne les a produites.
OPERATIONS = {
    "awa": [
        ("2026-06-01 08:15", Source.WAVE, "Salaire juin", 285000, "credit", "REVENU"),
        ("2026-06-02 18:40", Source.WAVE, "Boutique Keur Awa", 12500, "debit", "ALIM"),
        ("2026-06-05 09:05", Source.ORANGE_MONEY, "Recharge Woyofal", 10000, "debit", "FACTURE"),
        ("2026-06-09 13:20", Source.WAVE, "Dibiterie du Plateau", 4500, "debit", "RESTO"),
        ("2026-06-12 00:00", Source.BANQUE, "Virement loyer juin", 90000, "debit", "LOGEM"),
        ("2026-06-18 07:50", Source.ORANGE_MONEY, "Taxi Medina", 2000, "debit", "TRANSP"),
    ],
    "moussa": [
        ("2026-06-01 10:30", Source.ORANGE_MONEY, "Paiement mission", 150000, "credit", "REVENU"),
        ("2026-06-03 20:10", Source.WAVE, "Pass internet 5 Go", 5000, "debit", "TELECOM"),
        ("2026-06-07 16:45", Source.WAVE, "Pharmacie Liberte", 7800, "debit", "SANTE"),
        ("2026-06-15 00:00", Source.BANQUE, "Frais de tenue de compte", 2500, "debit", "FRAIS"),
        ("2026-06-21 11:25", Source.WAVE, "Tontine quartier", 20000, "debit", "EPARGNE"),
    ],
}


class Command(BaseCommand):
    help = "Crée les comptes de démonstration et leurs transactions fictives, s'ils n'existent pas."

    @transaction.atomic
    def handle(self, *args, **options):
        mot_de_passe = os.environ.get("MOT_DE_PASSE_DEMO", "")
        if not mot_de_passe:
            self.stdout.write("MOT_DE_PASSE_DEMO est vide : pas de compte de démonstration.")
            return
        for nom, operations in OPERATIONS.items():
            utilisateur, nouveau = get_user_model().objects.get_or_create(username=nom)
            if not nouveau:
                continue  # déjà créé : ne toucher ni au mot de passe ni aux données
            utilisateur.set_password(mot_de_passe)
            utilisateur.save()
            for numero, (date, source, libelle, montant, sens, categorie) in enumerate(operations, start=1):
                Transaction.objects.create(
                    utilisateur=utilisateur,
                    source=source,
                    cle_doublon=f"demo-{numero}",
                    date_heure=timezone.make_aware(datetime.fromisoformat(date)),
                    libelle=libelle,
                    libelle_normalise=normaliser_libelle(libelle),
                    montant_fcfa=montant,
                    sens=sens,
                    categorie_id=categorie,
                )
        self.stdout.write(f"Comptes de démonstration prêts : {', '.join(OPERATIONS)}.")
