"""Point d'entrée du serveur web (gunicorn)."""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "kalpe.settings")
application = get_wsgi_application()

# Après Django, qui doit être prêt. Le modèle se charge ici, avant le premier visiteur : sinon le premier import
# de chaque processus attendrait plusieurs secondes
from depenses.classement import modele_ou_rien  # noqa: E402

modele_ou_rien()
