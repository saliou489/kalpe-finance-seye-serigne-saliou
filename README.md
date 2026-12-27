# Kalpé Finance

Application web multi-utilisateurs de suivi des dépenses (projet individuel, L3 ISD, BEM TECH).

## Données

Placer l'archive fournie `kalpe_datasets.zip` et la décompresser dans `data/` (jamais versionnée).

## Installation

À compléter.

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
