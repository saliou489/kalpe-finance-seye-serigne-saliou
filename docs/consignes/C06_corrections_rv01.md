# C06 : corrections de la relecture 1, puis `v0.1`

## Objectif
Corriger ce que RV01 (`docs/revues/RV01.md`) a relevé sur l'import, et rien d'autre. Pas de modèle : les points 1 et 2 de RV01 sont pour C07, le point 6 pour EF6, le point 7 ne demande aucun changement.

## 1. À faire
- **D-15** : rejeter une opération datée dans le futur, motif « Date dans le futur ». La comparaison se fait au jour près, à l'heure de Dakar : une opération d'aujourd'hui est acceptée. Le lecteur reçoit la date du jour en paramètre, pour rester testable sans dépendre de l'horloge. Ajouter le cas au fichier d'exemple avec une date lointaine (2099).
- **RV01 n° 3** : trop de fichiers en un envoi : message clair au lieu de l'erreur 400 brute, et limite écrite sur la page. Vérifier aussi ce que voit l'utilisateur pour une erreur 403 (jeton CSRF) et 500 : page sobre en français, sans détail technique.
- **RV01 n° 4** : ajouter aux limites du rapport qu'un même identifiant avec un contenu différent est compté comme doublon.
- **RV01 n° 5** : donner une taille maximale au cache de `normaliser_libelle`.
- Un test pour la date future (hier, aujourd'hui, demain) et un pour le trop grand nombre de fichiers.

## 2. Contrôle
Les 40 relevés donnent toujours 2 087 lignes, 172 doublons, 1 915 opérations, 0 rejet. Les anciens tests passent sans être modifiés, sauf celui du fichier d'exemple, qui gagne une ligne rejetée. Mettre à jour le nombre de rejets partout où il est cité.

## 3. Fin d'étape
- `docs/planning.md` : cocher le 28/12.
- Commit (après le OK de Saliou) : `C06: corrections de la relecture 1`, avec cette consigne, `docs/decisions.md` et `docs/revues/RV01.md`.
- Puis étiquette annotée `v0.1` (« EF1 à EF4 validées ») sur ce commit, et la pousser.

## 4. Compte rendu
Format du §11 de `CLAUDE.md`, court.
