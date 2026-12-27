# Kalpé Finance

Application web multi-utilisateurs de suivi des dépenses (projet individuel, L3 ISD, BEM TECH).

## Données

Placer l'archive fournie `kalpe_datasets.zip` et la décompresser dans `data/` (jamais versionnée).

## Installation

À compléter.

## Utilisation de l'IA

| Outil | Usage | Parties concernées |
|---|---|---|
| Claude (Anthropic) | Préparation du dépôt, explications | Structure, .gitignore, README |
| Claude Code (Anthropic) | Écriture du code, des tests et de la documentation, à partir de consignes ; propositions de nettoyage soumises à validation | Audit et nettoyage des données (`ml/audit.py`, `ml/nettoyage.py`, `ml/libelles.py`, `ml/config.py`), `tests/test_audit.py`, `tests/test_nettoyage.py`, `docs/` |
