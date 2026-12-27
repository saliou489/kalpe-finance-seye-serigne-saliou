# C02 : nettoyage des données

## Objectif
Appliquer les décisions **validées** D-02 à D-10 (`docs/decisions.md`), et rien d'autre. Pas de Django, pas de modèle, pas de graphique : l'exploration sera C03.
Les fichiers de `data/kalpe_datasets/` ne sont jamais modifiés.

## 1. Avant de coder
- `ml/config.py` : passer `LIBELLE_MIN_PART` de 0,90 à 0,95 (D-09).
- Relancer `python -m ml.audit`, puis mettre à jour les chiffres repris dans `docs/rapport.md`. Dans l'audit généré, les règles ne « attendent » plus de validation : corriger la phrase.

## 2. Le code
- `ml/libelles.py` : `normaliser_libelle` y est déplacée depuis `ml/audit.py`, car l'application s'en servira aussi. Une seule version dans tout le projet.
- `ml/nettoyage.py`, lancé par `python -m ml.nettoyage` : une petite fonction par règle, qui reçoit un tableau et en renvoie un nouveau.

**L'ordre compte :**
1. exclure les copies (D-02) ;
2. `source` officielle (D-03), dates au format unique (D-04), montants en valeur absolue (D-05) ;
3. libellé vide : reprendre celui de la correction (D-08) ;
4. catégorie fausse **ou vide** : `categorie_initiale` de la correction, sinon catégorie unique du type (D-07, D-09) ;
5. catégorie fausse : catégorie majoritaire du libellé (95 %, 20 lignes au moins), seulement si elle est possible pour ce type. Ne jamais l'utiliser pour remplir une catégorie vide ;
6. incohérences restantes (catégorie impossible pour le type, LOGEM chez un hébergé) : catégorie vidée ;
7. montants 100 fois trop grands (D-06), en dernier, car la règle a besoin de la catégorie corrigée.

**À respecter :**
- Une catégorie connue par une correction d'utilisateur n'est jamais modifiée par les étapes 5 et 6. C'est `categorie_initiale` qui est reprise, pas `categorie_corrigee`, qui ne vaut que pour cet utilisateur.
- L'étape 5 est en deux fonctions : apprendre les catégories majoritaires sur un tableau, puis les appliquer à un autre. En validation, on les apprendra sur les seuls utilisateurs d'entraînement.
- Garder la trace : `categorie_origine`, `montant_origine`, et une colonne qui nomme la règle appliquée à la catégorie.
- Colonne `apprentissage` : vraie si la catégorie et le libellé sont remplis.
- Le test garde ses 64 465 lignes, dans le même ordre.

Sortie : `data/propre/transactions_train.csv` (ignoré par Git : le vérifier).

## 3. Chiffres de contrôle
Calculés à part par la session de pilotage. En cas d'écart, **ne pas ajuster le code pour tomber dessus** : chercher la cause et l'expliquer.

| Étape | Lignes |
|---|---|
| Après exclusion des copies | 419 302 |
| Libellés repris d'une correction | 27 |
| Catégories fausses corrigées : par une correction / par le type / par le libellé | 98 / 1 725 / 1 408 |
| Catégories vides remplies : par une correction / par le type | 135 / 2 504 |
| Catégories vidées : impossibles / loyers d'hébergés | 938 / 30 |
| Montants divisés par 100 | 396 |
| À la fin : sans catégorie / sans libellé / utilisables pour apprendre | 6 715 / 2 069 / 410 548 |

Limite connue, à signaler sans la traiter : une vingtaine de lignes sans catégorie ont un montant suspect. Elles seront revues quand le modèle les aura classées.

## 4. Livrables
- `docs/nettoyage.md`, **généré par le script** : `Étape | Règle | Lignes touchées | Exemple avant → après | Décision`.
- `tests/test_nettoyage.py` : un test par règle sur de petits tableaux, plus un pour l'ordre des étapes, un pour « une correction d'utilisateur n'est jamais écrasée » et un pour « le tableau d'entrée n'est pas modifié ».
- `docs/rapport.md` : section « Nettoyage », 10 lignes au maximum, avec un tableau avant/après.
- `README.md` : ajouter le nettoyage à la déclaration d'IA.
- Ne pas cocher le planning du 27/12 : la journée continue.

## 5. Commits (après le OK de Saliou)
1. `C02: décisions de nettoyage validées` : `docs/decisions.md` et cette consigne.
2. `C02: nettoyage des données` : le reste.

## 6. Compte rendu
Format du §11 de `CLAUDE.md`, en commençant par le tableau des chiffres obtenus face aux chiffres de contrôle.
