# C01 : mise en place et audit des données

## Objectif
Trouver et **compter** les anomalies des données, et **proposer** un traitement pour chacune.
Pour l'instant : aucune donnée modifiée, pas de nettoyage, pas de Django, pas de modèle.

## 1. Mise en place
- Environnement `.venv` et `requirements.txt` en versions exactes (pandas et pytest suffisent ici).
- `ml/config.py` : chemins relatifs vers `data/kalpe_datasets/` et graine.

## 2. Audit, lancé par `python -m ml.audit`
Un contrôle = une petite fonction testable (un tableau en entrée, les lignes concernées en sortie).

Sur `transactions_train.csv`, en signalant ce qui touche aussi `transactions_test.csv`, examiner au minimum :
- identifiants : `transaction_id` en double ; lignes identiques sous des identifiants différents ;
- valeurs manquantes, colonne par colonne ;
- écritures incohérentes de `source`, `type_operation`, `sens`, `categorie` (casse, espaces, codes absents de `categories.csv`) ;
- montants : non numériques, négatifs, nuls, non entiers, extrêmes (par rapport à la même catégorie et au même utilisateur) ;
- dates : format, hors période juillet 2024 à juin 2026, antérieures à l'inscription (à discuter) ;
- cohérence entre `sens`, `type_operation` et `categorie` ;
- `user_id` absents de `utilisateurs.csv`.

Vérifier aussi `utilisateurs.csv`, `budgets.csv` et `corrections_utilisateurs.csv` (la `categorie_initiale` est-elle celle du train ?).

- Les fautes de frappe et abréviations des libellés ne sont pas des lignes à supprimer : les signaler à part, la normalisation s'en chargera.
- Aucune ligne du test ne pourra être supprimée : les 64 465 prédictions sont obligatoires.
- Une anomalie hors de cette liste : l'ajouter.

## 3. Livrables
- `docs/audit_anomalies.md`, **généré par le script** : `Anomalie | Fichier | Lignes | Exemple | Proposition (corriger, exclure, conserver) | Pourquoi`.
- `docs/decisions.md` : une entrée « proposée » par règle de nettoyage (à partir de D-02), avec les options quand il y a un vrai choix.
- `tests/test_audit.py` : un test par contrôle, sur de petits tableaux écrits dans le test.
- `docs/rapport.md` : section « Audit des anomalies », 10 lignes au maximum.
- `docs/planning.md` : cocher la colonne « Fait » du 25/12.

## 4. Commits (après le OK de Saliou)
1. `C01: mission de relecture, décisions et planning` : ce qui était déjà en attente dans `docs/` et `CLAUDE.md`, plus cette consigne.
2. `C01: audit des données` : le reste.

## 5. Compte rendu
Format du §11 de `CLAUDE.md`, en commençant par les anomalies classées de la plus gênante à la moins gênante.
