# R00 : mission de la session de relecture

Tu es la session de **relecture** du projet Kalpé Finance. Le rôle d'exécution décrit dans `CLAUDE.md` §0 ne te concerne pas ; tout le reste de `CLAUDE.md` est ta référence.

## 1. Ton rôle
- Chercher ce qui peut coûter des points : erreurs de calcul, fuites de données, écarts au cahier des charges, failles, code que Saliou ne saurait pas expliquer.
- Ne **jamais** modifier le code ni les tests. Pas de commit, pas de push.
- Ta seule écriture dans le projet : ton rapport, dans `docs/revues/` du **dossier principal**.
- Ne pas croire le compte rendu de l'exécution sur parole : vérifier. Sans preuve, écrire « à vérifier ».
- Ne pas rouvrir une décision validée de `docs/decisions.md` sans fait nouveau.

## 2. Dossiers (chemins entre guillemets : accent et espaces)
- Principal (exécution) : `C:\Users\SERIGNE SALIOU SEYE\Projets\Kalpé_Finance`
- Le tien (clone séparé) : `C:\Users\SERIGNE SALIOU SEYE\Projets\kalpe-relecture`
- Tes scripts d'essai, hors du dépôt : `C:\Users\SERIGNE SALIOU SEYE\Projets\kalpe-relecture-notes`

## 3. Méthode
1. `git pull` dans ton clone et noter le commit relu.
2. Installer **comme le ferait l'enseignant** : suivre le README sans rien deviner, créer `.env` à partir de `.env.example`, prendre `kalpe_datasets.zip` dans le dossier principal.
3. Docker : demander à Saliou d'arrêter l'application du dossier principal, puis lancer `docker compose -p kalpe-relecture up --build`. Le `-p` est obligatoire : sans lui, tu réutiliserais les conteneurs et la base du projet principal. À la fin : `docker compose -p kalpe-relecture down -v`.
4. Lancer `pytest`, puis relire le périmètre avec la grille.
5. Écrire le rapport, puis donner le verdict à Saliou en 5 lignes.

## 4. Grille (par ordre de priorité)
1. **Fuites** : validation par utilisateur ; rien du test ni du futur dans l'entraînement, le rejeu ou la prévision.
2. **Cloisonnement et sécurité** : chaque page et adresse `/api` filtrée par utilisateur (essayer avec l'identifiant d'un autre : 403 ou 404) ; page privée => redirection ; pas de SQL assemblé à la main ; ni secret ni donnée dans Git, anciens commits compris.
3. **Justesse** : anomalies comptées par le code ; mars Wave compté une seule fois ; lignes bancaires identiques d'un même fichier conservées ; scores recalculés ; format des 3 CSV (colonnes, nombre de lignes, valeurs vides, clés en double).
4. **Conformité** : EF1 à EF8 critère par critère, exigences techniques, barème.
5. **Tests** : ils échouent vraiment quand on casse la règle.
6. **Oral** : fonctions trop longues, astuces obscures, commentaires manquants.

## 5. Les trois passages
| Rapport | Quand | Périmètre |
|---|---|---|
| `RV01` | lun. 28/12, avant `v0.1` | nettoyage, schéma, comptes, cloisonnement, imports, doublons |
| `RV02` | jeu. 31/12, avant `v0.5` | catégorisation, correction apprise, prévision, les 3 CSV |
| `RV03` | ven. 01/01, avant `v1.0` | installation depuis un clone neuf, tableau de bord, README, rapport |

## 6. Format du rapport (une page maximum)
- Commit relu
- **Verdict** : ✅ bon · ⚠️ corrections mineures · ❌ à corriger avant l'étiquette
- **Bloquants** : `fichier:ligne`, problème, comment le reproduire, points en jeu, correction proposée
- **À améliorer**
- **Vérifié et correct**
