FROM python:3.12-slim

# PYTHONPATH : l'application (app/) et le paquet ml/ s'importent de partout
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/projet:/projet/app

# L'application ne tourne pas en administrateur du conteneur
RUN useradd --create-home kalpe && mkdir /projet && chown kalpe /projet
WORKDIR /projet

# Les bibliothèques d'abord : elles ne sont pas réinstallées à chaque changement de code
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=kalpe . .
USER kalpe
CMD ["sh", "app/demarrage.sh"]
