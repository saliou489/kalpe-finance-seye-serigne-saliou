# C12 : corrections de la relecture 2, puis `v0.5`

## Objectif
Traiter les 7 points de `docs/revues/RV02.md`, et rien d'autre. Ni le design, ni une nouvelle fonction (C13). Les modèles et les 3 CSV notés ne changent pas.

## 1. À faire
1. **Démonstration d'`awa`** (n° 1) : remplacer dans ses relevés inventés un achat d'alimentation de **juin** par « Boutique Mode Sandaga », pour le même montant. Le total de juin et les trois alertes de départ ne changent pas. Choisir un montant tel qu'après la correction en « Habillement et beauté », l'Alimentation passe **sous 80 %** de son plafond : l'alerte « presque atteint » disparaît sous les yeux du jury. Vérifier que le modèle classe bien cet achat en Alimentation, et que la prévision d'électricité reste au-dessus de son plafond. Mettre à jour l'étape 5 du README, puis la suivre mot à mot sur une base neuve.
2. **Comparaison trompeuse** (n° 2) : pas de comparaison quand la période commence après la dernière opération ; écrire que rien n'a été importé. Un test pour ce cas et pour le mois des alertes.
3. **Cloisonnement des corrections** (n° 3) : le test demandé, avec A et B qui corrigent le même commerce. Vérifier qu'il échoue bien si on retire `.pour(...)` ligne 34, puis ligne 46.
4. **Évaluation** (n° 4) : dire dans le document généré que 1 580 étiquettes jugées fausses sont retirées de la validation, et donner les deux chiffres (0,956 et 0,951 ; 0,939 et 0,934), **calculés par le script**. Reprendre l'essentiel en une phrase dans le rapport. `ml.evaluer` dure environ 15 minutes.
5. Commentaire faux sur `order_by()` (n° 5) : retirer l'appel et le commentaire, aux deux endroits.
6. Test du WAPE avec deux totaux différents (n° 6).
7. Durée avec des centaines de corrections (n° 7) : une phrase dans les limites du rapport.

## 2. Fin d'étape
- `docs/planning.md` : cocher le 31/12.
- Commit (après le OK de Saliou) : `C12: corrections de la relecture 2`, avec cette consigne et `docs/revues/RV02.md`.
- Puis étiquette annotée `v0.5` (« EF1 à EF8 en place, 3 fichiers notés ») sur ce commit, et la pousser.

## 3. Compte rendu
Format du §11 de `CLAUDE.md`, court, en commençant par le parcours « Boutique Mode Sandaga » : ce que Saliou voit avant et après la correction.
