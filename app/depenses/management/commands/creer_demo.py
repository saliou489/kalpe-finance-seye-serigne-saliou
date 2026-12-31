"""Crée les deux comptes de démonstration. Lancée à chaque démarrage, donc rejouable sans doublon."""

import os
from datetime import datetime
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from depenses import plafonds
from depenses.importation import importer_releve
from depenses.models import Source, Transaction
from ml.libelles import normaliser_libelle

# awa : six mois de relevés inventés (janvier à juin 2026), importés comme ceux d'un vrai utilisateur
RELEVES = Path(__file__).resolve().parents[2] / "demo"
# Choisis pour montrer chaque alerte en juin 2026 : restaurants dépassés, alimentation presque atteinte,
# et factures à risque en juillet. Les autres sont respectés
PLAFONDS = {"RESTO": 20000, "ALIM": 50000, "FACTURE": 16000, "TRANSP": 20000, "TELECOM": 10000, "LOISIR": 10000}

# moussa : quelques opérations inventées, pour montrer le cloisonnement. Date, source, libellé, montant, sens, catégorie.
# Catégories posées à la main : ni score ni origine, car aucun modèle ne les a produites
OPERATIONS_MOUSSA = [
    ("2026-06-01 10:30", Source.ORANGE_MONEY, "Paiement mission", 150000, "credit", "REVENU"),
    ("2026-06-03 20:10", Source.WAVE, "Pass internet 5 Go", 5000, "debit", "TELECOM"),
    ("2026-06-07 16:45", Source.WAVE, "Pharmacie Liberte", 7800, "debit", "SANTE"),
    ("2026-06-15 00:00", Source.BANQUE, "Frais de tenue de compte", 2500, "debit", "FRAIS"),
    ("2026-06-21 11:25", Source.WAVE, "Tontine quartier", 20000, "debit", "EPARGNE"),
]


def remplir_awa(utilisateur):
    for releve in sorted(RELEVES.glob("awa_*.csv")):
        importer_releve(utilisateur, releve.name, releve.read_bytes())
    plafonds.enregistrer(utilisateur, PLAFONDS)


def remplir_moussa(utilisateur):
    for numero, (date, source, libelle, montant, sens, categorie) in enumerate(OPERATIONS_MOUSSA, start=1):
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


COMPTES = {"awa": remplir_awa, "moussa": remplir_moussa}


class Command(BaseCommand):
    help = "Crée les comptes de démonstration et leurs opérations inventées, s'ils n'existent pas."

    @transaction.atomic
    def handle(self, *args, **options):
        mot_de_passe = os.environ.get("MOT_DE_PASSE_DEMO", "")
        if not mot_de_passe:
            self.stdout.write("MOT_DE_PASSE_DEMO est vide : pas de compte de démonstration.")
            return
        for nom, remplir in COMPTES.items():
            utilisateur, nouveau = get_user_model().objects.get_or_create(username=nom)
            if not nouveau:
                continue  # déjà créé : ne toucher ni au mot de passe ni aux données
            utilisateur.set_password(mot_de_passe)
            utilisateur.save()
            remplir(utilisateur)
        self.stdout.write(f"Comptes de démonstration prêts : {', '.join(COMPTES)}.")
