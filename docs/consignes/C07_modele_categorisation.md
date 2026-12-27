# C07 : modèle de catégorisation et `categories_test.csv`

## Objectif
Une baseline par mots-clés, un modèle appris, une évaluation honnête, une analyse d'erreurs et le premier CSV noté.
**Pas de branchement dans l'application** : ce sera C08. Pas de prévision, pas de rejeu.

## 1. D'abord D-16
- `ml/libelles.py` : garder les nombres de 1 ou 2 chiffres ; retirer ceux de 3 chiffres ou plus et les téléphones masqués. Exemples à tester : « Groupe Kane 3 », « Envoi 78*****34 », « Compteur 70624 », « Forfait mensuel 5Go ».
- Relancer audit, nettoyage et exploration, puis mettre à jour tous les chiffres cités (rapport, README). Repères du pilotage : l'étape 5 du nettoyage corrige environ 1 485 lignes au lieu de 1 408, et environ 909 catégories impossibles sont vidées au lieu de 938. Expliquer un écart, ne pas l'ajuster.
- `libelle_normalise` déjà enregistré dans la base : le recalculer par une migration, sinon anciennes et nouvelles lignes ne se compareraient plus.

## 2. Baseline
`ml/regles.py` : mots-clés lisibles par catégorie, sur le libellé et le sens, avec une réponse par défaut. Écrite en regardant seulement les utilisateurs d'entraînement. Elle doit être honnête : ni bâclée pour flatter le modèle, ni interminable.

## 3. Modèle (D-17)
- `ml/categorisation.py` : TF-IDF de morceaux de mots (2 à 5 lettres, dans les mots) et de mots (1 à 3, chiffres compris), montant en tranches, sens ; régression logistique. Une seule chaîne scikit-learn, enregistrée d'un bloc.
- Point de départ du pilotage : `SGDClassifier(loss="log_loss", alpha=1e-6, average=True, max_iter=12, tol=None)`, montant en tranches logarithmiques, colonnes hors texte pondérées à 0,5. Essayer quelques réglages, sans chercher le dernier millième.
- `python -m ml.evaluer` mesure ; `python -m ml.entrainer` entraîne sur toutes les lignes utilisables, enregistre le modèle et écrit `predictions/categories_test.csv`. Graine fixée : deux exécutions donnent le même CSV.
- Le modèle est enregistré dans `modeles/`, **ignoré par Git pour l'instant**. Donner sa taille : le versionner ou non est une décision de Saliou (D-18, à proposer).

## 4. Évaluation
- **GroupKFold à 5 groupes, par utilisateur.** F1 macro de chaque groupe, moyenne et écart, pour la baseline et le modèle.
- **Pas de fuite (RV01 n° 1)** : dans chaque groupe, repartir des étiquettes d'avant l'étape 5 du nettoyage et réapprendre les catégories majoritaires sur les seuls utilisateurs d'entraînement. Le vocabulaire et le modèle aussi.
- Donner deux scores : étiquettes de validation **sans** l'étape 5 (le plus prudent), et **avec** la règle apprise à l'entraînement. Dire lequel est mis en avant et pourquoi. Repère du pilotage, avec le fichier nettoyé tel quel : 0,957 à 0,959.
- Mesurer l'effet de D-16 (avec et sans petits numéros) et celui du type d'opération (avec et sans), sur les mêmes groupes.
- Score de confiance : par tranche de score, la part de bonnes réponses. Si 0,9 annoncé ne vaut pas environ 90 % de bonnes réponses, le dire.
- Les catégories FACTURE, FRAIS, RETRAIT, REVENU et TELECOM peuvent sembler parfaites parce que le nettoyage les a déduites du type : le mentionner.

## 5. Analyse d'erreurs (1 point)
`notebooks/02_categorisation.ipynb`, exécuté de bout en bout : matrice de confusion, F1 par catégorie, et **au moins 20 erreurs lues une par une**, tirées au hasard avec la graine, chacune avec sa cause. Regrouper les causes et les compter. Vérifier en particulier « Envoi + numéro masqué » (rien à apprendre) et « Station Shop Baobab » (carburant ou repas).

## 6. Fichier noté
`categories_test.csv` : `transaction_id,categorie_predite`, 64 465 lignes dans l'ordre du fichier fourni, UTF-8, virgule. Un test vérifie colonnes, nombre de lignes, aucune valeur vide, aucun doublon, mêmes identifiants que le test, codes connus. Comparer la répartition des catégories à celle du train et signaler toute anomalie.

## 7. Livrables
- Tests : normalisation, baseline, chaîne du modèle sur un petit jeu inventé, absence d'utilisateur commun entre entraînement et validation, format du CSV.
- `docs/evaluation_categorisation.md` **généré par le script** ; `docs/rapport.md` : section « Catégorisation », 15 lignes au maximum, avec la comparaison à la baseline.
- `README.md` : commandes, déclaration d'IA. Ne pas cocher le 29/12.

## 8. Commits (après le OK de Saliou)
1. `C07: petits numéros gardés dans les libellés (D-16)`, avec cette consigne et `docs/decisions.md`
2. `C07: baseline, modèle et évaluation par utilisateur`
3. `C07: analyse d'erreurs et categories_test.csv`

## 9. Compte rendu
Format du §11 de `CLAUDE.md`, en commençant par le tableau baseline / modèle, puis les 3 causes d'erreur principales avec un exemple chacune.
