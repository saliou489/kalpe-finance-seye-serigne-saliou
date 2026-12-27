"""Charge les 15 catégories du projet : l'application en a besoin, et data/ n'est pas dans le dépôt."""

from django.db import migrations

# Copie de data/kalpe_datasets/categories.csv
CATEGORIES = [
    ("ALIM", "Alimentation", "depense"),
    ("RESTO", "Restauration", "depense"),
    ("TRANSP", "Transport", "depense"),
    ("LOGEM", "Logement", "depense"),
    ("FACTURE", "Eau et électricité", "depense"),
    ("TELECOM", "Téléphone et internet", "depense"),
    ("SANTE", "Santé", "depense"),
    ("EDUC", "Éducation et formation", "depense"),
    ("LOISIR", "Loisirs et abonnements", "depense"),
    ("HABILL", "Habillement et beauté", "depense"),
    ("FAMILLE", "Famille et cérémonies", "depense"),
    ("FRAIS", "Frais financiers", "depense"),
    ("EPARGNE", "Épargne et tontine", "neutre"),
    ("RETRAIT", "Retrait d'espèces", "neutre"),
    ("REVENU", "Revenus", "revenu"),
]


def charger(apps, schema_editor):
    Categorie = apps.get_model("depenses", "Categorie")
    Categorie.objects.bulk_create(Categorie(code=c, libelle=l, type=t) for c, l, t in CATEGORIES)


def retirer(apps, schema_editor):
    apps.get_model("depenses", "Categorie").objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [("depenses", "0001_initial")]

    operations = [migrations.RunPython(charger, retirer)]
