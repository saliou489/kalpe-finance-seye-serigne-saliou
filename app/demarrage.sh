#!/bin/sh
# Prépare la base puis lance le serveur. Chaque étape peut être rejouée sans rien casser.
set -e
python app/manage.py migrate --noinput
python app/manage.py collectstatic --noinput
python app/manage.py creer_demo
# exec : le serveur reçoit directement l'ordre d'arrêt de Docker
# timeout : 30 s par défaut, trop court pour plusieurs gros relevés envoyés ensemble
exec gunicorn kalpe.wsgi --bind 0.0.0.0:8000 --workers 2 --timeout 120
