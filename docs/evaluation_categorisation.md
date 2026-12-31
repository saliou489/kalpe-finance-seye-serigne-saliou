# Évaluation de la catégorisation

> Fichier généré par `python -m ml.evaluer` : ne pas le modifier à la main.

## Méthode

- **GroupKFold à 5 groupes, par utilisateur** : chaque utilisateur du train est évalué une fois, par un modèle qui ne l'a jamais vu, comme dans le test.
- **Pas de fuite** : dans chaque groupe, on repart des étiquettes d'avant l'étape 5 du nettoyage. Les catégories majoritaires par libellé, le vocabulaire et le modèle sont réappris sans les utilisateurs de validation.
- **Deux jeux d'étiquettes de validation** : *sans* l'étape 5, et *avec* l'étape 5 apprise à l'entraînement.
- **1 580 étiquettes jugées fausses sont retirées** de la validation ; l'effet sur le score est mesuré plus bas.
- F1 macro : moyenne des F1 des 15 catégories, chacune comptant autant. C'est la mesure notée.
- Les mots-clés de la baseline ont été choisis en lisant une partie du train : elle n'est donc pas désavantagée face au modèle.

## Baseline et modèle

| | Utilisateurs | Baseline, sans étape 5 | Modèle, sans étape 5 | Baseline, avec | Modèle, avec |
|---|---|---|---|---|---|
| Groupe 1 | 104 | 0,864 | 0,957 | 0,867 | 0,960 |
| Groupe 2 | 104 | 0,866 | 0,958 | 0,869 | 0,960 |
| Groupe 3 | 104 | 0,866 | 0,954 | 0,869 | 0,957 |
| Groupe 4 | 104 | 0,868 | 0,956 | 0,871 | 0,958 |
| Groupe 5 | 104 | 0,866 | 0,955 | 0,869 | 0,958 |
| **Moyenne** | | **0,866** | **0,956** | **0,869** | **0,959** |
| Écart type | | 0,002 | 0,001 | 0,001 | 0,001 |

**Score mis en avant : sans l'étape 5.** Cette étape corrige les étiquettes avec les libellés, que le modèle lit aussi : corriger la validation ainsi peut l'avantager. Sans elle, quelques étiquettes restent fausses et comptent comme des erreurs du modèle : le score est donc plutôt sous-estimé.

Part de bonnes réponses, sans étape 5 : baseline 85,2 %, modèle 96,0 %.

## Le test sera plus difficile que la validation

**22 % des commerces fréquents du test n'existent pas dans le train.** La validation par utilisateur ne le montre pas : les utilisateurs du train fréquentent tous les mêmes commerces. On recommence donc en cachant à l'entraînement la même part de commerces, tirés au hasard, avec toutes leurs écritures.

| | F1 macro moyen |
|---|---|
| Baseline (elle ne connaît aucun commerce) | 0,866 |
| Modèle, commerces tous connus | 0,956 |
| **Modèle, commerces nouveaux comme dans le test** | **0,939** |

C'est l'estimation la plus honnête de la note attendue. Le score de confiance est alors plus optimiste : 95,9 % annoncés en moyenne, 94,2 % de bonnes réponses. Limite : la part de commerces cachés est la même, mais leur choix est un tirage au hasard.

## Étiquettes retirées de la validation

**1 580 étiquettes jugées fausses ne sont pas comptées** dans les autres scores de ce document : catégorie impossible pour le type d'opération, ou loyer payé par un hébergé. La bonne catégorie est inconnue, donc on ne peut pas dire si le modèle a raison. Il redonne l'étiquette jugée fausse 0 fois ; dans la colonne de droite, toutes les autres comptent comme des erreurs du modèle.

| F1 macro moyen | Sans ces étiquettes | En les comptant |
|---|---|---|
| Modèle, commerces tous connus | 0,956 | 0,951 |
| Modèle, commerces nouveaux comme dans le test | 0,939 | 0,934 |

Si les réponses du test contiennent les mêmes erreurs, la note attendue est plutôt celle de droite.

## Ce que change chaque choix

Écart mesuré sur les mêmes groupes que le modèle retenu, étiquettes sans étape 5.

| Variante | Groupes | F1 macro | Écart |
|---|---|---|---|
| Modèle retenu | 5 | 0,9559 | +0,0000 |
| Commerces nouveaux, comme dans le test | 5 | 0,9393 | -0,0167 |
| Sans les petits numéros (avant D-16) | 5 | 0,9314 | -0,0245 |
| Avec le type d'opération | 5 | 0,9559 | -0,0001 |
| Dix fois moins de frein (alpha 1e-7) | 1 | 0,9558 | -0,0007 |
| Dix fois plus de frein (alpha 1e-5) | 1 | 0,9535 | -0,0030 |
| Montant et sens à poids entier | 1 | 0,9567 | +0,0002 |

## F1 par catégorie, de la plus difficile à la plus facile

| Catégorie | Lignes | Baseline | Modèle | Étiquette déduite du type |
|---|---|---|---|---|
| EDUC | 4 683 | 0,729 | 0,898 |  |
| FAMILLE | 29 139 | 0,858 | 0,901 |  |
| HABILL | 14 104 | 0,743 | 0,925 |  |
| EPARGNE | 10 652 | 0,921 | 0,931 |  |
| LOGEM | 7 249 | 0,913 | 0,936 |  |
| RESTO | 47 753 | 0,769 | 0,937 |  |
| TRANSP | 67 223 | 0,824 | 0,941 |  |
| LOISIR | 16 564 | 0,767 | 0,943 |  |
| SANTE | 8 488 | 0,803 | 0,959 |  |
| ALIM | 80 261 | 0,762 | 0,969 |  |
| FACTURE | 25 234 | 0,986 | 1,000 | oui |
| FRAIS | 8 580 | 0,965 | 1,000 | oui |
| TELECOM | 50 173 | 0,977 | 1,000 | oui |
| RETRAIT | 16 261 | 0,975 | 1,000 | oui |
| REVENU | 23 566 | 1,000 | 1,000 | oui |

**À lire avec prudence** : FACTURE, FRAIS, RETRAIT, REVENU, TELECOM peuvent sembler parfaites parce que le nettoyage a déduit leur étiquette du type d'opération. Leurs étiquettes n'ont donc presque plus d'erreur, contrairement aux autres.

## Score de confiance

Si le score était une vraie probabilité, les colonnes « annoncé » et « bonnes réponses » seraient égales.

| Score | Lignes | Annoncé en moyenne | Bonnes réponses, sans étape 5 | Bonnes réponses, avec |
|---|---|---|---|---|
| 0,00 à 0,50 | 8 927 | 42,3 % | 35,5 % | 35,5 % |
| 0,50 à 0,60 | 8 675 | 55,1 % | 47,5 % | 47,5 % |
| 0,60 à 0,70 | 5 258 | 63,8 % | 52,7 % | 52,7 % |
| 0,70 à 0,80 | 2 224 | 74,9 % | 67,8 % | 67,8 % |
| 0,80 à 0,90 | 3 648 | 86,0 % | 91,3 % | 91,3 % |
| 0,90 à 0,95 | 9 935 | 93,0 % | 95,0 % | 95,1 % |
| 0,95 à 0,99 | 70 690 | 97,9 % | 99,0 % | 99,3 % |
| 0,99 à 1,00 | 300 573 | 99,7 % | 99,5 % | 99,7 % |

- Autour de 0,9 (de 0,85 à 0,95) : 92,0 % annoncés en moyenne, 94,8 % de bonnes réponses sur 12 314 lignes ; le score est fiable.
- Sous 0,8 : 54,1 % annoncés en moyenne, 46,1 % de bonnes réponses sur 25 084 lignes ; le score est **trop optimiste**.
