# Kalpé Finance

Application web multi-utilisateurs de suivi des dépenses (projet individuel, L3 ISD, BEM TECH).

## Installation et lancement

Il faut Git et Docker Desktop, démarré. Quatre commandes, dans PowerShell ou un terminal Linux ou macOS :

```
git clone https://github.com/saliou489/kalpe-finance-seye-serigne-saliou.git
cd kalpe-finance-seye-serigne-saliou
cp .env.example .env
docker compose up
```

L'application est prête quand le terminal affiche `Listening at`. Ouvrir http://localhost:8000. Le premier lancement télécharge les images ; les suivants fonctionnent sans Internet.

- Arrêter : `Ctrl+C`. Tout effacer, base comprise : `docker compose down -v`.
- Port 8000 déjà pris : changer `PORT` dans `.env`.
- Après une modification du code : `docker compose up --build`.

### Comptes de démonstration

| Utilisateur | Mot de passe | Contenu |
|---|---|---|
| `awa` | `Kalpe-Demo-2026` | 6 transactions fictives |
| `moussa` | `Kalpe-Demo-2026` | 5 transactions fictives |

Pour voir le cloisonnement : ouvrir une transaction de `awa`, copier son adresse, se connecter en `moussa` et la coller. La réponse est « Page introuvable » (404).

### Tests

Dans un second terminal, l'application étant lancée :

```
docker compose exec app pytest
```

## Données

L'application démarre sans elles. Pour l'audit, le nettoyage et l'exploration, décompresser l'archive fournie `kalpe_datasets.zip` dans `data/` (jamais versionnée).

### Exploration (facultatif, inutile à l'application)

```
pip install -r requirements-notebook.txt
python -m ml.nettoyage
python -m ml.exploration
jupyter nbconvert --to notebook --execute --inplace notebooks/01_exploration.ipynb
```

## Utilisation de l'IA

| Outil | Usage | Parties concernées |
|---|---|---|
| Claude (Anthropic) | Préparation du dépôt, explications | Structure, .gitignore, README |
| Claude Code (Anthropic) | Écriture du code, des tests et de la documentation, à partir de consignes ; propositions de nettoyage soumises à validation | Audit, nettoyage et exploration des données (`ml/audit.py`, `ml/nettoyage.py`, `ml/exploration.py`, `ml/libelles.py`, `ml/config.py`), `notebooks/01_exploration.ipynb`, `tests/test_audit.py`, `tests/test_nettoyage.py`, `tests/test_exploration.py`, `docs/` |
| Claude Code (Anthropic) | Écriture de l'application, à partir de consignes | Docker, `app/` (comptes, schéma, transactions), `tests/test_application.py`, `docs/schema.md` |
