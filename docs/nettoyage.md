# Nettoyage du train

> Fichier généré par `python -m ml.nettoyage` : ne pas le modifier à la main.
> Règles validées dans `docs/decisions.md`. Les fichiers d'origine ne sont pas modifiés.

## Règles, dans l'ordre d'application

| Étape | Règle | Lignes touchées | Exemple avant → après | Décision |
|---|---|---|---|---|
| 1 | Copie exclue | 4 193 | T0000189 : deux lignes → une | D-02 |
| 2 | `source` officielle | 16 772 | T0000006 : « WAVE  » → « Wave » | D-03 |
| 2 | Date au format unique | 12 579 | T0000086 : « 01/07/2024 09:14 » → « 2024-07-01 09:14:00 » | D-04 |
| 2 | Montant en valeur absolue | 1 677 | T0000007 : « -2900 » → « 2900 » | D-05 |
| 3 | Libellé repris d'une correction | 27 | T0005046 : «  » → « CB Sow Services » | D-08 |
| 4 | Catégorie fausse corrigée par une correction | 98 | T0000539 : « TELECOM » → « TRANSP » | D-09 |
| 4 | Catégorie vide remplie par une correction | 135 | T0014791 : «  » → « TRANSP » | D-07 |
| 4 | Catégorie fausse corrigée par le type | 1 725 | T0000788 : « SANTE » → « TELECOM » | D-09 |
| 4 | Catégorie vide remplie par le type | 2 504 | T0000020 : «  » → « FRAIS » | D-07 |
| 5 | Catégorie fausse corrigée par le libellé | 1 484 | T0000317 : « FAMILLE » → « TRANSP » | D-09 |
| 6 | Catégorie impossible pour le type, vidée | 909 | T0000187 : « FRAIS » → «  » | D-09 |
| 6 | Loyer d'un hébergé, catégorie vidée | 30 | T0005086 : « LOGEM » → «  » | D-09 |
| 7 | Montant divisé par 100 | 396 | T0002276 : « 230000 » → « 2300 » | D-06 |

## Avant et après

| Contrôle | Avant | Après |
|---|---|---|
| Lignes | 423 495 | 419 302 |
| Copies | 4 193 | 0 |
| `source` non officielle | 16 934 | 0 |
| Dates JJ/MM/AAAA | 12 688 | 0 |
| Montants négatifs | 1 696 | 0 |
| Montants 100 fois trop grands | 399 | 0 |
| Catégories impossibles pour le type | 3 348 | 0 |
| Loyers d'hébergés | 190 | 0 |
| Sans catégorie | 8 459 | 6 686 |
| Sans libellé | 2 116 | 2 069 |
| Utilisables pour apprendre | 412 958 | 410 577 |

## À savoir

- Variantes de libellés (D-10, D-16) : toutes conservées telles quelles ; la normalisation ne sert qu'à comparer.
- Une catégorie connue par une correction n'est jamais modifiée par les règles suivantes.
- Test : 64 465 lignes, aucune ligne retirée ni modifiée par les règles 1 et 2.
- Colonnes ajoutées : `montant_origine`, `categorie_origine`, `regle_categorie`, `connue_par_correction`, `apprentissage`.
- Limite : 20 lignes sans catégorie ont un montant supérieur à 20 fois la médiane de l'utilisateur pour ce type. Non traitées : à revoir quand le modèle les aura classées.
