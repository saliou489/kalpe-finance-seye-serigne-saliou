# C03 : exploration, 3 constats utiles au client

## Objectif
Trois constats **chiffrés** tirés du train nettoyé, chacun relié à une fonction de l'application (barème : 1 point).
Pas de Django, pas de modèle, pas de nouvelle règle de nettoyage.

## 1. Le code
- `ml/exploration.py`, lancé par `python -m ml.exploration` : une petite fonction par constat, qui part de `data/propre/transactions_train.csv`. Seule source des chiffres.
- `notebooks/01_exploration.ipynb` : appelle ces fonctions, montre les 3 graphiques, commente. Exécuté de bout en bout, sorties enregistrées, aucun tableau de transactions ligne à ligne.
- Un graphique par constat, enregistré dans `docs/figures/` (PNG), avec titre qui dit la conclusion, axes et unités.
- matplotlib et les outils de notebook vont dans `requirements-notebook.txt` (versions exactes, Python 3.11 à 3.14) : l'application n'en a pas besoin.

« Dépense » = `sens` débit et catégorie de type `depense`. Épargne et retraits sont exclus. Les lignes sans catégorie ne sont pas comptées : dire combien et quel montant elles représentent.

## 2. Les constats à vérifier
Pistes mesurées à part par la session de pilotage. Les recalculer ; en cas d'écart, chercher la cause sans ajuster le code. Si une piste ne tient pas, le dire et en proposer une autre.

| Constat | Repères | Ce que l'application en fait |
|---|---|---|
| **L'argent est éparpillé** : presque tout le monde utilise les 4 moyens de paiement | 513 utilisateurs sur 520 ; Wave 52,8 % des dépenses, Orange Money 32,9 %, Banque 8,8 %, Espèces 5,5 % | Import des 3 formats dans une seule vue (EF3) |
| **Les fêtes font bondir les dépenses** | Mai 2026 (Tabaski) : environ 191 millions, contre 135 en avril et 138 en juin | Prévision qui tient compte des fêtes (EF7) |
| **Les plafonds sont dépassés presque chaque mois** | Au moins un plafond dépassé dans 94 % des couples utilisateur et mois | Alerte avant le dépassement (EF8) |

Points de méthode :
- Fêtes : comparer aux mois voisins, préciser quelles catégories montent (FAMILLE et HABILL attendues), et vérifier sur les deux années. La date d'une fête peut tomber en début de mois : regarder alors le mois d'avant.
- Plafonds : ne comparer que les catégories qui ont un plafond, et donner aussi le taux par catégorie. Un taux de 94 % peut venir de plafonds fixés trop bas : le mentionner.
- Ne pas présenter un lien comme une cause prouvée. Les données sont simulées : le dire.

## 3. Livrables
- `docs/rapport.md` : section « Constats pour le client », 12 lignes au maximum : constat, chiffre, conséquence pour l'application.
- `tests/test_exploration.py` : un test par fonction, sur de petits tableaux.
- `README.md` : déclaration d'IA et commande pour installer les outils de notebook.
- Ne pas cocher le planning du 27/12.

## 4. Commit (après le OK de Saliou)
`C03: exploration et constats pour le client` (cette consigne comprise).

## 5. Compte rendu
Format du §11 de `CLAUDE.md`, en commençant par les 3 constats en une phrase chacun.
