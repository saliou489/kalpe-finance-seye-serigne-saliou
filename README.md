# Kalpé Finance

Application web multi-utilisateurs de suivi des dépenses : elle importe des relevés Wave, Orange Money et banque, les classe, apprend des corrections et prévoit le mois suivant. Projet individuel de Serigne Saliou Seye, L3 ISD, BEM TECH.

Rapport du projet : [docs/rapport.pdf](docs/rapport.pdf).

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
- Après une modification du code : `docker compose up --build`.

### En cas de problème

| Ce que l'on voit | Que faire |
|---|---|
| `failed to connect to the docker API`, ou `Cannot connect to the Docker daemon` | Docker Desktop n'est pas démarré : l'ouvrir, attendre qu'il soit prêt, puis relancer `docker compose up` |
| `port is already allocated`, ou `ports are not available` | Le port 8000 est occupé : mettre `PORT=8001` dans `.env`, relancer `docker compose up`, puis ouvrir http://localhost:8001 |
| Le premier lancement semble figé sur `Downloading` ou `pip install` | Il télécharge les images et les bibliothèques : plusieurs minutes, davantage si la connexion est lente. Laisser finir |
| Le téléchargement s'arrête sur une erreur (`timeout`, `connection reset`) | Relancer `docker compose up` : les étapes déjà finies ne sont pas refaites. Si l'erreur revient, changer de réseau |

### Comptes de démonstration

| Utilisateur | Mot de passe | Contenu |
|---|---|---|
| `awa` | `Kalpe-Demo-2026` | 160 opérations inventées, de janvier à juin 2026, et 6 plafonds |
| `moussa` | `Kalpe-Demo-2026` | 5 opérations inventées |

Les relevés d'`awa` (`app/depenses/demo/`) passent par l'import normal : le modèle les classe, avec ses erreurs. Une base déjà créée n'est pas modifiée : pour avoir ces données, repartir à neuf avec `docker compose down -v` (toute la base est effacée), puis `docker compose up --build`.

### Commencer par le tableau de bord

Se connecter en `awa`. La page d'accueil montre juin 2026, le dernier mois de ses relevés :

1. Le graphique des mois : la Korité est écrite en mars, la Tabaski en mai, et juillet, hachuré, est la prévision.
2. Trois alertes, une de chaque sorte : « Dépassé » (Restauration), « Presque atteint » (Alimentation), « Risque le mois prochain » (Eau et électricité, d'après la prévision de juillet). Au-delà de trois, les moins graves sont repliées.
3. Choisir « 3 mois » ou des dates : la période reste dans l'adresse. Un plafond étant mensuel, les alertes portent sur le dernier mois de la période.
4. Dans « Où part l'argent », chaque plafond dit « Il vous reste X F » ou « Dépassé de X F ». Cliquer sur une catégorie : ses opérations de la période.
5. « Plafonds » : un montant est proposé par catégorie ; rien n'est enregistré sans validation.
6. « Transactions » : chercher un commerce (« marche » trouve « Marché »), puis « Exporter en CSV » pour ouvrir la liste affichée dans Excel.
7. Toujours dans « Transactions », le modèle a mis en Alimentation l'achat « Boutique Mode Sandaga » du 9 juin (10 000 F). Cliquer sur « Changer », choisir « Habillement et beauté », puis « Valider » : l'application propose de changer aussi les deux autres achats, de mars et de mai. Cliquer sur « Mettre en Habillement et beauté », puis revenir au « Tableau de bord » : l'Alimentation est passée de 89 % à 69 % de son plafond, et son alerte a disparu.

Sur un écran étroit, le menu s'ouvre avec le bouton en haut à droite. La lune, à côté, passe en mode nuit ; le choix reste dans le navigateur.

La même chose en JSON : http://localhost:8000/api/tableau-de-bord/ (mêmes filtres : `?periode=3mois`, ou `?periode=dates&du=2026-04-01&au=2026-05-15`).

Pour voir le cloisonnement : ouvrir une transaction de `awa`, copier son adresse, se connecter en `moussa` et la coller. La réponse est « Page introuvable » (404).

### Essayer l'import

Menu « Importer un relevé » : choisir un ou plusieurs fichiers CSV. Le format (Wave, Orange Money ou banque) est reconnu par le contenu.

- `docs/fichiers_exemple/banque_avec_erreurs.csv` : relevé inventé, 2 opérations ajoutées et 12 lignes rejetées avec leur motif. Une seule est ajoutée si `tests/donnees/banque.csv` est déjà importé : le même salaire est dans les deux.
- `tests/donnees/` : un relevé inventé et sain par format. Les deux fichiers Wave ont le mois de mars en commun, compté une seule fois.
- « Imports » garde l'historique ; cliquer sur un fichier montre ses lignes rejetées.
- Chaque opération importée reçoit une catégorie et un score de confiance. Sous 80 %, elle porte la mention « à vérifier » ; le filtre du même nom, en haut des transactions, les réunit.

### Essayer la correction apprise

Corriger une opération apprend à l'application ce commerce, pour cet utilisateur seulement. Avec les relevés fournis (`data/kalpe_datasets/exports_bruts/`) :

1. Importer `U0601_wave_2026T1.csv`. Dans « Transactions », cliquer sur « Changer » à côté de « CB Marché Mermoz 4 », choisir « Famille et cérémonies », puis « Valider ».
2. L'application propose aussi « CB Macrhe Mermoz 4 », déjà importée : accepter ou non.
3. Importer `U0601_wave_mars_juin.csv` : « Achat Marche Mermoz 4 » et « Marché Mermoz 4 » arrivent en « Famille et cérémonies », classées par « Correction ».
4. Les mêmes fichiers chez un autre utilisateur restent en « Alimentation ». « Corrections » permet d'oublier un choix, puis d'« Annuler » cet oubli.

### Voir la prévision

Menu « Prévision » : budget du mois qui suit la dernière opération, par catégorie et au total, avec ses limites. Il faut au moins 3 mois d'historique : `awa` en a 6 ; `moussa` n'en a qu'un, la page dit combien il en manque. Avec les relevés fournis, importer les 4 fichiers `U0601_*.csv` : la page prévoit juillet 2026. La même chose en JSON : http://localhost:8000/api/previsions/.

### Tests

Dans un second terminal, l'application étant lancée :

```
docker compose exec app pytest
```

Contrôle des 40 relevés de `exports_bruts/`, si les données sont dans `data/` (dans PowerShell) :

```
docker compose run --rm -v "${PWD}/data:/projet/data:ro" app pytest -s tests/test_exports_bruts.py
```

## Contenu du dépôt

| Dossier | Contenu |
|---|---|
| `app/` | Application Django : comptes, import, transactions, corrections, plafonds, tableau de bord |
| `ml/` | Audit, nettoyage, entraînement, prévision, rejeu des corrections |
| `modeles/` | Modèle entraîné et effets de mois, lus par l'application |
| `notebooks/` | Exploration, analyse d'erreurs, comparaison des prévisions |
| `predictions/` | Les 3 fichiers CSV notés |
| `tests/` | Tests pytest et relevés inventés |
| `docs/` | Rapport, décisions, audit, évaluations, schéma de la base, consignes et relectures |
| `data/` | À créer : données fournies, jamais versionnées |

## Données

L'application démarre et classe les opérations sans elles : le modèle entraîné est dans le dépôt (`modeles/`). Pour l'audit, le nettoyage, l'exploration et le modèle, décompresser l'archive fournie `kalpe_datasets.zip` dans `data/` (jamais versionnée).

### Exploration (facultatif, inutile à l'application)

```
pip install -r requirements-notebook.txt
python -m ml.nettoyage
python -m ml.exploration
jupyter nbconvert --to notebook --execute --inplace notebooks/01_exploration.ipynb
```

### Modèle de catégorisation

Après `python -m ml.nettoyage` :

```
python -m ml.evaluer
python -m ml.entrainer
jupyter nbconvert --to notebook --execute --inplace notebooks/02_categorisation.ipynb
```

- `ml.evaluer` (environ 15 minutes) compare la baseline et le modèle sur des utilisateurs jamais vus et écrit `docs/evaluation_categorisation.md`.
- `ml.entrainer` (environ 1 minute) apprend sur tout le train, enregistre `modeles/categorisation.joblib` et écrit `predictions/categories_test.csv`. Deux exécutions donnent les mêmes prédictions. Le modèle du dépôt est définitif (D-18) : pour un simple essai, annuler ensuite avec `git checkout -- modeles/`.

### Rejeu des corrections

Après `python -m ml.nettoyage` : `python -m ml.rejouer` (environ 20 secondes) écrit `predictions/corrections_rejeu.csv` et affiche le taux d'apprentissage, l'effet du seuil et les opérations touchées à tort.

### Prévision du budget

Après `python -m ml.nettoyage` : `python -m ml.prevoir` (moins d'une minute) compare les méthodes, puis écrit `docs/evaluation_prevision.md`, `predictions/budget_juillet_2026.csv` et `modeles/effets_mois.csv`, lu par l'application. Graphiques :

```
jupyter nbconvert --to notebook --execute --inplace notebooks/03_prevision.ipynb
```

## Utilisation de l'IA

Outils : Claude et Claude Code (Anthropic). **L'étudiant décide** : chaque règle de nettoyage et chaque choix de méthode est validé par lui (`docs/decisions.md`, D-01 à D-31).

| Outil | Usage | Parties concernées |
|---|---|---|
| Claude | Préparation du dépôt, rédaction des consignes, vérification des résultats, explication du code | Structure, `.gitignore`, `README.md`, `docs/consignes/`, `docs/planning.md` |
| Claude Code | Écriture du code, des tests et de la documentation, à partir de ces consignes | Tout le dépôt, en détail ci-dessous |
| Claude Code, session séparée | Relecture, sans modifier le code ni les tests | `docs/revues/` |

Détail de ce que Claude Code a écrit :

| Sujet | Fichiers | Décisions de l'étudiant |
|---|---|---|
| Audit, nettoyage, exploration | `ml/audit.py`, `ml/nettoyage.py`, `ml/exploration.py`, `ml/libelles.py`, `ml/config.py`, `notebooks/01_exploration.ipynb`, `tests/test_audit.py`, `tests/test_nettoyage.py`, `tests/test_exploration.py` | D-02 à D-10 |
| Catégorisation : baseline, modèle, évaluation, lecture et classement des erreurs | `ml/regles.py`, `ml/categorisation.py`, `ml/evaluer.py`, `ml/entrainer.py`, `ml/erreurs.py`, `notebooks/02_categorisation.ipynb`, `tests/test_categorisation.py` | D-16 à D-19 |
| Correction apprise et rejeu | `ml/preferences.py`, `ml/rejouer.py`, `app/depenses/corrections.py` et ses pages, `tests/test_preferences.py`, `tests/test_corrections.py` | D-20 à D-24 |
| Prévision | `ml/prevision.py`, `ml/prevoir.py`, `app/depenses/previsions.py` et sa page, `notebooks/03_prevision.ipynb`, `tests/test_prevision.py`, `tests/test_previsions_application.py` | D-12, D-25, D-26 |
| Plafonds, alertes, tableau de bord | `app/depenses/plafonds.py`, `app/depenses/tableau.py` et leurs pages, `tests/test_plafonds.py`, `tests/test_tableau.py` | D-27 à D-30 |
| Design, recherche, export CSV, graphique des mois, « Annuler » | `app/static/`, `app/templates/`, `tests/test_design.py`, `tests/test_ajouts.py` | D-31, maquette choisie |
| Comptes, base, import, classement des opérations | Docker, le reste de `app/`, `tests/test_application.py`, `tests/test_classement.py`, `tests/test_releves.py`, `tests/test_import.py`, `tests/test_exports_bruts.py` | D-01, D-13 à D-15 |
| Relevés inventés | `app/depenses/demo/`, `tests/donnees/`, `docs/fichiers_exemple/` | |
| Documents | `README.md`, `docs/` : rapport, décisions, évaluations, schéma | |
