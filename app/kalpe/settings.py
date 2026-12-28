"""Réglages de l'application. Tout ce qui est secret ou change d'un PC à l'autre vient de .env."""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

DOSSIER_APP = Path(__file__).resolve().parent.parent

# Une clé par défaut dans le code serait publique : mieux vaut refuser de démarrer
SECRET_KEY = os.environ.get("SECRET_KEY", "")
if not SECRET_KEY:
    raise ImproperlyConfigured("SECRET_KEY est absente : copier .env.example en .env, puis relancer.")

DEBUG = os.environ.get("DEBUG", "0") == "1"
ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",  # écrit 12 500 et non 12500
    "comptes",
    "depenses",
]

# L'ordre compte : la connexion se vérifie après l'identification de l'utilisateur
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "comptes.middleware.ConnexionObligatoire",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "kalpe.urls"
WSGI_APPLICATION = "kalpe.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [DOSSIER_APP / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "kalpe"),
        "USER": os.environ.get("POSTGRES_USER", "kalpe"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
        "HOST": os.environ.get("POSTGRES_HOST", "base"),
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Comptes
AUTH_USER_MODEL = "comptes.Utilisateur"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"django.contrib.auth.password_validation.{nom}"}
    for nom in (
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    )
]
LOGIN_URL = "connexion"
LOGIN_REDIRECT_URL = "transactions"
LOGOUT_REDIRECT_URL = "connexion"

# Langue et heure
LANGUAGE_CODE = "fr"
TIME_ZONE = "Africa/Dakar"
USE_TZ = True

# Fichiers statiques, tous locaux : l'application fonctionne sans Internet
STATIC_URL = "static/"
STATICFILES_DIRS = [DOSSIER_APP / "static"]
STATIC_ROOT = DOSSIER_APP / "staticfiles"

# Import des relevés. 1 Mo : environ 13 000 lignes, soit des années de relevés d'une personne.
# Le nombre de lignes est limité aussi : 1 Mo de lignes minuscules occuperait le serveur plus de 30 s
TAILLE_MAX_RELEVE_MO = 1
LIGNES_MAX_RELEVE = 20_000
LIGNES_PAR_LOT = 1000
DATA_UPLOAD_MAX_NUMBER_FILES = 100  # réglage de Django : au-delà, il refuse l'envoi entier

# Journaux. Avec DEBUG=0, Django n'écrit pas les erreurs 500 dans le terminal : elles seraient invisibles.
# La trace montre le code et le message de l'erreur, sans les réglages ni les champs du formulaire
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"ligne": {"format": "{asctime} {levelname} {name} : {message}", "style": "{"}},
    "handlers": {"terminal": {"class": "logging.StreamHandler", "formatter": "ligne"}},
    "root": {"handlers": ["terminal"], "level": "WARNING"},
    # Remplace la sortie par défaut de Django ; ses messages remontent à « root »
    "loggers": {"django": {"handlers": [], "level": "WARNING", "propagate": True}},
}

# Affichage
TRANSACTIONS_PAR_PAGE = 50  # vaut aussi pour les imports et les lignes rejetées
