"""La clé de doublon de la banque contient le libellé entier (D-13) : 200 caractères ne suffisaient pas."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("depenses", "0002_categories")]

    operations = [
        migrations.AlterField(model_name="transaction", name="cle_doublon", field=models.CharField(max_length=300)),
    ]
