"""Tables de l'application. Les règles importantes sont posées dans la base, pas seulement dans le code."""

import math
from datetime import datetime, time, timedelta

from django.conf import settings
from django.db import models
from django.db.models import CheckConstraint, Index, Q, UniqueConstraint
from django.utils import timezone

from ml import config


class DonneesUtilisateur(models.QuerySet):
    def pour(self, utilisateur):
        """Seul point d'accès des vues aux données : rien ne sort sans dire à qui elles appartiennent."""
        return self.filter(utilisateur=utilisateur)


class DonneesTransaction(DonneesUtilisateur):
    def a_verifier(self):
        """Même règle que Transaction.a_verifier, en SQL. Une opération sans score n'est jamais retenue."""
        return self.filter(score_confiance__lt=config.SCORE_A_VERIFIER)

    def depenses(self):
        """Seule définition d'une dépense : de l'argent sorti, hors épargne et retraits. Sans catégorie, on ne sait pas."""
        return self.filter(sens="debit", categorie__type=Categorie.Type.DEPENSE)

    def entre(self, debut, fin):
        """Du jour `debut` au jour `fin`, tous deux compris."""
        minuit, lendemain = [timezone.make_aware(datetime.combine(jour, time.min)) for jour in (debut, fin + timedelta(days=1))]
        return self.filter(date_heure__gte=minuit, date_heure__lt=lendemain)


# Valeurs identiques à celles des fichiers fournis
class Source(models.TextChoices):
    WAVE = "Wave", "Wave"
    ORANGE_MONEY = "Orange Money", "Orange Money"
    BANQUE = "Banque", "Banque"
    ESPECES = "Espèces", "Espèces"


class Categorie(models.Model):
    class Type(models.TextChoices):
        DEPENSE = "depense", "Dépense"
        NEUTRE = "neutre", "Neutre"
        REVENU = "revenu", "Revenu"

    code = models.CharField(max_length=10, primary_key=True)
    libelle = models.CharField("libellé", max_length=50)
    type = models.CharField(max_length=10, choices=Type.choices)

    class Meta:
        constraints = [CheckConstraint(condition=Q(type__in=["depense", "neutre", "revenu"]), name="categorie_type_connu")]

    def __str__(self):
        return self.libelle


class Import(models.Model):
    """Un fichier de relevé importé, avec son bilan."""

    # db_index=False, ici et plus bas : l'index (utilisateur, ...) de la table sert déjà à chercher par utilisateur
    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, db_index=False)
    source = models.CharField(max_length=20, choices=Source.choices)
    nom_fichier = models.CharField(max_length=255)
    date_import = models.DateTimeField(auto_now_add=True)
    nb_ajoutees = models.PositiveIntegerField(default=0)
    nb_doublons = models.PositiveIntegerField(default=0)
    nb_rejetees = models.PositiveIntegerField(default=0)

    objects = DonneesUtilisateur.as_manager()

    class Meta:
        indexes = [Index(fields=["utilisateur", "date_import"], name="import_utilisateur_date")]
        constraints = [CheckConstraint(condition=Q(source__in=Source.values), name="import_source_connue")]

    @property
    def classement(self):
        """Compté à l'affichage : les opérations classées plus tard sont comprises."""
        operations = Transaction.objects.pour(self.utilisateur_id).filter(import_releve=self)
        return {"classees": operations.exclude(categorie=None).count(), "a_verifier": operations.a_verifier().count()}


class LigneRejetee(models.Model):
    """Ligne d'un relevé refusée à l'import. Son propriétaire est celui de l'import."""

    import_releve = models.ForeignKey(Import, on_delete=models.CASCADE, related_name="lignes_rejetees")
    numero_ligne = models.PositiveIntegerField()
    contenu = models.TextField()
    motif = models.CharField(max_length=200)


class Transaction(models.Model):
    class Sens(models.TextChoices):
        DEBIT = "debit", "Débit"
        CREDIT = "credit", "Crédit"

    class Origine(models.TextChoices):
        MODELE = "modele", "Modèle"
        CORRECTION = "correction", "Correction"
        REGLE = "regle", "Règle"

    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, db_index=False)
    # Effacer la trace d'un import n'efface pas les opérations
    import_releve = models.ForeignKey(Import, on_delete=models.SET_NULL, null=True, blank=True)
    source = models.CharField(max_length=20, choices=Source.choices)
    reference_origine = models.CharField(max_length=50, blank=True)  # vide pour la banque
    cle_doublon = models.CharField(max_length=300)  # calculée par releves.cles_doublon (D-13)
    date_heure = models.DateTimeField()
    libelle = models.CharField("libellé", max_length=255)
    libelle_normalise = models.CharField(max_length=255)
    type_operation = models.CharField(max_length=30, blank=True)  # inconnu pour Wave et la banque
    montant_fcfa = models.PositiveIntegerField()  # le signe est porté par « sens »
    sens = models.CharField(max_length=6, choices=Sens.choices)

    # PROTECT : une catégorie utilisée ne peut pas être supprimée. Vide tant que rien n'a classé l'opération
    categorie = models.ForeignKey(Categorie, on_delete=models.PROTECT, null=True, blank=True)
    score_confiance = models.FloatField(null=True, blank=True)
    origine_categorie = models.CharField(max_length=10, choices=Origine.choices, blank=True)

    objects = DonneesTransaction.as_manager()

    class Meta:
        # L'identifiant départage les dates égales : sinon une ligne pourrait changer de page
        ordering = ["-date_heure", "-id"]
        indexes = [Index(fields=["utilisateur", "date_heure"], name="transaction_utilisateur_date")]
        constraints = [
            UniqueConstraint(fields=["utilisateur", "source", "cle_doublon"], name="transaction_sans_doublon"),
            CheckConstraint(condition=Q(montant_fcfa__gt=0), name="transaction_montant_positif"),
            CheckConstraint(
                condition=Q(score_confiance__isnull=True) | Q(score_confiance__gte=0, score_confiance__lte=1),
                name="transaction_score_entre_0_et_1",
            ),
            CheckConstraint(condition=Q(source__in=Source.values), name="transaction_source_connue"),
            CheckConstraint(condition=Q(sens__in=["debit", "credit"]), name="transaction_sens_connu"),
            CheckConstraint(
                condition=Q(origine_categorie__in=["", "modele", "correction", "regle"]),
                name="transaction_origine_connue",
            ),
        ]

    def __str__(self):
        return f"{self.libelle} ({self.montant_fcfa} FCFA)"

    def classer_par_correction(self, categorie_id):
        """Choix de l'utilisateur : le score du modèle et « à vérifier » n'ont plus de sens. N'enregistre rien."""
        self.categorie_id, self.score_confiance = categorie_id, None
        self.origine_categorie = self.Origine.CORRECTION

    @property
    def heure_connue(self):
        """Le relevé de la banque ne donne que le jour : afficher 00:00 serait faux."""
        return self.source != Source.BANQUE

    @property
    def a_verifier(self):
        """Le modèle hésite : à l'utilisateur de regarder (D-19)."""
        return self.score_confiance is not None and self.score_confiance < config.SCORE_A_VERIFIER

    @property
    def score_pourcent(self):
        """Arrondi vers le bas : 0,799 s'affiche 79 %, car « 80 %, à vérifier » semblerait contredire le seuil."""
        # round : en binaire, 0,29 x 100 donne 28,999999999999996
        return None if self.score_confiance is None else math.floor(round(self.score_confiance * 100, 9))


class Correction(models.Model):
    """Catégorie choisie par l'utilisateur pour une opération. Les corrections « retenues » sont ses préférences.

    Une correction remplacée ou oubliée reste en base, sans effet : elle prouve que l'opération a été corrigée à la main.
    """

    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, db_index=False)
    transaction = models.ForeignKey(Transaction, on_delete=models.CASCADE)
    libelle_normalise = models.CharField(max_length=255)
    # Vide si l'opération n'était pas encore classée
    categorie_initiale = models.ForeignKey(Categorie, on_delete=models.PROTECT, related_name="+", null=True, blank=True)
    categorie_corrigee = models.ForeignKey(Categorie, on_delete=models.PROTECT, related_name="+")
    date_correction = models.DateTimeField(auto_now_add=True)
    retenue = models.BooleanField(default=True)  # vrai : s'applique aux opérations suivantes du même commerce

    objects = DonneesUtilisateur.as_manager()

    class Meta:
        indexes = [Index(fields=["utilisateur", "libelle_normalise"], name="correction_utilisateur_libelle")]


class Plafond(models.Model):
    """Montant à ne pas dépasser chaque mois dans une catégorie."""

    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, db_index=False)
    categorie = models.ForeignKey(Categorie, on_delete=models.PROTECT)
    plafond_mensuel_fcfa = models.PositiveIntegerField()

    objects = DonneesUtilisateur.as_manager()

    class Meta:
        constraints = [
            UniqueConstraint(fields=["utilisateur", "categorie"], name="plafond_unique_par_categorie"),
            CheckConstraint(condition=Q(plafond_mensuel_fcfa__gt=0), name="plafond_positif"),
        ]
