"""Correction apprise (EF6) : préférence retenue ou non, et opération corrigée sans catégorie de départ."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("depenses", "0004_libelles_normalises")]

    operations = [
        migrations.AddField("correction", "retenue", models.BooleanField(default=True)),
        migrations.AlterField("correction", "categorie_initiale", models.ForeignKey(
            blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+",
            to="depenses.categorie")),
    ]
