# C14 : rapport final, README et installation à blanc

## Objectif
Rendre le projet remettable : un rapport PDF clair, un README exact et la preuve que l'application démarre depuis un clone neuf. Aucune fonction nouvelle, aucun changement de calcul, de modèle ou des 3 CSV notés. L'étiquette `v1.0` ne se pose pas ici : elle attend la relecture 3.

## 1. Rapport (`docs/rapport.md`, puis `docs/rapport.pdf`, 8 pages au maximum)
Le lecteur est le correcteur. Il cherche, dans cet ordre, ce que demande le cahier : audit des anomalies, choix de modélisation, résultats comparés à la baseline, analyse d'erreurs, limites et pistes.

1. **En tête** : titre, Serigne Saliou Seye, L3 ISD, BEM TECH, 2026-2027, M. Badji, adresse du dépôt. Pas de page de garde vide : elle compterait dans les 8 pages.
2. **Résumé** d'une demi-page : le besoin, ce qui est livré, et un tableau des 3 résultats notés (obtenu, demandé, baseline). Préciser lesquels sont mesurés en validation : la note du test n'est pas connue.
3. **Ordre des parties** : résumé, données (audit, nettoyage, constats), architecture et import, catégorisation, correction apprise, prévision, application, limites et pistes, usage de l'IA en une phrase avec renvoi au README.
4. **Limites et pistes** (nouvelle partie) : rassembler les limites déjà écrites qui comptent pour le client, 6 au plus, sans les répéter ailleurs en entier. Pistes : connexion directe à Wave et Orange Money, non faite car le cahier exclut les API réelles (D-11) ; réentraînement avec les corrections ; accélération de l'import quand les corrections sont très nombreuses ; effet des fêtes calé sur leur date plutôt que sur le mois. Ne promettre aucun gain non mesuré.
5. **Figures** : une des trois de `docs/figures/` (les fêtes), une capture du tableau de bord d'`awa` en mode clair, et une petite du téléphone. Seules les données inventées de la démonstration apparaissent.
6. **Style** : phrases courtes, mots simples, chaque sigle expliqué à sa première apparition (F1 macro, WAPE, GroupKFold). Chaque chiffre est relu dans sa source (`docs/evaluation_*.md`, `docs/audit_anomalies.md`, sortie du rejeu). En cas d'écart, le signaler au lieu de choisir.
7. **PDF** : texte d'au moins 10,5 points, tableaux non coupés, pages numérotées, texte sélectionnable. S'il dépasse 8 pages, couper du texte, pas la taille des lettres. Produire le PDF avec un outil déjà présent (navigateur sans fenêtre, par exemple), sans rien ajouter à `requirements.txt`. Ouvrir chaque page et la regarder.

## 2. README
- Il reste exact et se lit vite : installation, comptes et démonstration en premier, le reste ensuite.
- Ajouter une courte table des dossiers du dépôt, et un lien vers `docs/rapport.pdf`.
- Regrouper la table « Utilisation de l'IA » si deux lignes disent la même chose, sans rien cacher : outil, usage, parties concernées, et qui décide.
- Ajouter « En cas de problème » : Docker Desktop non démarré, port 8000 occupé, premier téléchargement lent ou bloqué.

## 3. Installation à blanc
1. Cloner le dépôt GitHub dans un dossier temporaire hors du projet, puis suivre le README **mot à mot**. Seuls écarts permis : un nom de projet Docker à part (`-p kalpe-blanc`) et un autre port, pour ne pas toucher aux bases existantes. Construire l'image sans cache.
2. Vérifier : durée totale jusqu'à `Listening at`, connexion d'`awa`, les 3 alertes, le parcours « Boutique Mode Sandaga » du README, l'import d'un fichier de `tests/donnees/`, et la suite de tests.
3. Arrêter, relancer, et vérifier que les données sont toujours là.
4. Supprimer **seulement** le projet `kalpe-blanc` et son dossier temporaire. Lister les autres projets Docker qui restent (`kalpe-essai`, `kalpe-c13`), sans les supprimer : Saliou décide.

L'essai sans Internet sera fait par Saliou, Wi-Fi coupé : ne pas le prétendre fait.

## 4. Contrôles avant remise
- Aucun fichier interdit dans **tout** l'historique Git (`data/`, `transactions_train.csv`, zip, sujet, `.env`), aucun secret ni relevé réel.
- Les 3 CSV notés : colonnes, nombre de lignes, aucune valeur vide, aucune clé en double.
- Tous les liens et chemins du README et du rapport existent.

## 5. Fin d'étape
- `docs/planning.md` : le travail du vendredi 1er est reporté au samedi 2, l'écrire tel quel.
- Commit après le OK de Saliou : `C14: rapport final et README`, avec cette consigne.

## 6. Compte rendu
Format du §11 de `CLAUDE.md`, court. Commencer par : le nombre de pages du PDF, la durée de l'installation à blanc, et tout chiffre du rapport qui a dû être corrigé.
