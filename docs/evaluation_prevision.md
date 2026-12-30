# Évaluation de la prévision

> Fichier généré par `python -m ml.prevoir` : ne pas le modifier à la main.

## Données et règle du jeu

- Table de 6 240 lignes (520 utilisateurs x 12 catégories) et 24 mois, zéros compris : 25,2 % des cases valent 0.
- D-07 : 6 656 lignes sans catégorie ont été classées par le modèle. La règle des montants 100 fois trop grands, repassée sur elles, en a corrigé 13.
- Laissés à part, faute de libellé et de catégorie : 30 débits, 490 025 FCFA en tout.
- **Jamais le futur** : pour prévoir un mois, une méthode ne reçoit que les mois d'avant ; les effets de mois sont recalculés à chaque fois. Limite : le nettoyage et le modèle de catégorisation, eux, ont vu les 24 mois. Ils servent à lire les opérations passées, pas à prévoir.
- WAPE : somme des écarts divisée par la somme des dépenses. Seuil pour tous les points : 0,56 ; points partiels : 0,61.

## Les quatre méthodes sur trois mois passés

| Méthode | avril 2026 | mai 2026 | juin 2026 | **Moyenne** |
|---|---|---|---|---|
| Moyenne des 3 derniers mois | 0,624 | 0,572 | 0,672 | **0,623** |
| Moyenne de 12 mois | 0,568 | 0,545 | 0,565 | **0,559** |
| Médiane de tout l'historique | 0,514 | 0,551 | 0,513 | **0,526** |
| Médiane et effet du mois (retenue) | 0,513 | 0,512 | 0,527 | **0,517** |

## Est-ce stable ? Les mêmes méthodes sur 12 mois

| Mois prévu | Moyenne des 3 derniers mois | Moyenne de 12 mois | Médiane de tout l'historique | Médiane et effet du mois (retenue) |
|---|---|---|---|---|
| juillet 2025 | 0,633 | 0,560 | 0,525 | 0,517 |
| août 2025 | 0,572 | 0,525 | 0,504 | 0,485 |
| septembre 2025 | 0,598 | 0,545 | 0,527 | 0,523 |
| octobre 2025 | 0,628 | 0,560 | 0,533 | 0,530 |
| novembre 2025 | 0,634 | 0,559 | 0,523 | 0,519 |
| décembre 2025 | 0,615 | 0,558 | 0,529 | 0,529 |
| janvier 2026 | 0,631 | 0,576 | 0,531 | 0,530 |
| février 2026 | 0,614 | 0,577 | 0,524 | 0,526 |
| mars 2026 | 0,594 | 0,542 | 0,525 | 0,501 |
| avril 2026 | 0,624 | 0,568 | 0,514 | 0,513 |
| mai 2026 | 0,572 | 0,545 | 0,551 | 0,512 |
| juin 2026 | 0,672 | 0,565 | 0,513 | 0,527 |
| **Moyenne** | **0,616** | **0,557** | **0,525** | **0,518** |

La méthode retenue fait mieux que la médiane simple 10 mois sur 12.

## Effet des fêtes

| Mois prévu | WAPE, médiane | WAPE, retenue | Total prévu face au réel, retenue |
|---|---|---|---|
| août 2025 (Magal de Touba) | 0,504 | 0,485 | -18,1 % |
| mars 2026 (Korité) | 0,525 | 0,501 | -19,6 % |
| mai 2026 (Tabaski) | 0,551 | 0,512 | -30,7 % |
| Moyenne des mois de fête | 0,527 | 0,499 | -22,8 % |
| Moyenne des autres mois | 0,524 | 0,524 | -18,2 % |

- L'effet du mois sert surtout ces mois-là : c'est là que la méthode retenue s'écarte le plus de la médiane simple. La Korité et le Magal sont tombés le même mois en 2025 et en 2026, ou en 2024 et en 2025 : ils sont donc attendus.
- Les fêtes musulmanes avancent d'environ 11 jours par an, et la méthode regarde le même mois de l'année. La Tabaski du 7 juin 2025 a gonflé mai **et** juin 2025. Celle du 27 mai 2026 ne pèse que sur mai : la prévision de mai 2026 est trop basse (-30,7 %), et celle de juin 2026 rajoute une fête qui n'y est plus (WAPE 0,527, contre 0,513 pour la médiane simple).

### Faut-il ajouter le Magal du 2 août 2026 à juillet ? (D-12 : non)

Hausse mesurée en août 2024, seul Magal connu avant tous les mois évalués.

| Hausse | Mois sans fête | Hausse ajoutée à tort | Août 2025 (Magal) | Hausse oubliée à tort |
|---|---|---|---|---|
| août rapporté à juillet | 0,524 | 0,563 | 0,485 | 0,517 |
| août rapporté à la moyenne de juillet et septembre | 0,524 | 0,541 | 0,485 | 0,504 |

Le résultat dépend de la façon de mesurer la hausse : par rapport à juillet, elle contient aussi ce qui distingue un mois d'août ordinaire. Août n'a pas d'exemple sans Magal dans les données : on ne peut pas séparer les deux.

## Effet des montants aberrants

Les 409 montants divisés par 100 au nettoyage (D-06) sont remis dans l'historique. Les dépenses à prévoir restent les vraies. WAPE moyen des 3 mois.

| Méthode | Montants corrigés | Montants aberrants remis | Écart |
|---|---|---|---|
| Moyenne des 3 derniers mois | 0,623 | 0,681 | +0,058 |
| Moyenne de 12 mois | 0,559 | 0,630 | +0,071 |
| Médiane de tout l'historique | 0,526 | 0,526 | +0,000 |
| Médiane et effet du mois (retenue) | 0,517 | 0,527 | +0,010 |

Une moyenne répartit un montant 100 fois trop grand sur tous les mois prévus. La médiane ne regarde que le rang des mois : un mois énorme y compte comme un mois un peu cher. La méthode retenue y est un peu plus sensible, car les effets de mois viennent de totaux.

## WAPE par catégorie (méthode retenue, 3 mois réunis)

| Catégorie | WAPE | Part des dépenses | Mois sans aucune dépense | Total prévu face au réel |
|---|---|---|---|---|
| LOGEM | 0,057 | 13,2 % | 40,5 % | +3,0 % |
| ALIM | 0,405 | 22,6 % | 0,1 % | -13,0 % |
| TRANSP | 0,443 | 10,1 % | 0,5 % | -10,0 % |
| TELECOM | 0,471 | 4,1 % | 2,1 % | -13,8 % |
| RESTO | 0,475 | 7,8 % | 1,9 % | -14,0 % |
| FAMILLE | 0,635 | 18,2 % | 10,7 % | -23,2 % |
| FACTURE | 0,641 | 6,0 % | 16,1 % | -18,0 % |
| LOISIR | 0,797 | 3,6 % | 26,2 % | -29,8 % |
| HABILL | 0,847 | 7,3 % | 29,6 % | -35,4 % |
| SANTE | 1,001 | 3,4 % | 51,7 % | -70,0 % |
| EDUC | 1,009 | 3,4 % | 68,4 % | -97,9 % |
| FRAIS | 1,034 | 0,5 % | 49,6 % | -56,7 % |

- Un WAPE proche de 1 veut dire que prévoir 0 ferait aussi bien : la catégorie est **presque imprévisible**. C'est le cas des dépenses absentes environ un mois sur deux ou plus : on sait qu'elles arriveront, pas quand.
- LOGEM est l'exception : beaucoup de zéros aussi, mais presque tous chez les hébergés. Les locataires paient à peu près le même loyer chaque mois.

## Pourquoi prévoir le total à part (D-26)

| Mois prévu | Somme des 12 catégories | Total prévu à part |
|---|---|---|
| avril 2026 | -19,4 % | -7,8 % |
| mai 2026 | -30,7 % | -20,2 % |
| juin 2026 | -5,9 % | +7,5 % |

La différence s'affiche en « Imprévus » dans l'application.

## Juillet 2026 face à juillet 2025

- Prévu pour juillet 2026, somme des 6 240 valeurs : **113,6 millions de FCFA**. Réel de juillet 2025 : 135,9 millions. Écart : -16,4 %.
- L'écart vient de la méthode, pas d'une baisse attendue des dépenses : la médiane compte 0 pour une dépense rare et ignore les mois exceptionnels. Appliquée à juillet 2025 avec le seul passé, elle donnait déjà -17,3 %.
- Le total prévu à part (D-26) est de 129,5 millions, soit -4,7 % face à juillet 2025.
- La somme basse est voulue dans le fichier noté : le WAPE additionne des écarts absolus, et la médiane est la valeur qui les réduit. Relever toutes les prévisions de 10 % rapprocherait le total, mais le WAPE moyen des 3 mois passerait de 0,517 à 0,532.

## Avec un historique court, comme dans l'application

Mêmes utilisateurs, 12 mois évalués, mais on ne garde que les derniers mois de chacun. Les effets viennent du calendrier moyen, comme `modeles/effets_mois.csv`.

| Historique | WAPE moyen |
|---|---|
| 3 mois | 0,593 |
| 6 mois | 0,546 |
| 12 mois | 0,524 |
| tout, effets de chaque mois (méthode notée) | 0,518 |
