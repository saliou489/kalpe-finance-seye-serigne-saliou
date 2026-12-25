# CLAUDE.md : règles du projet Kalpé Finance

> Lu à chaque session Claude Code. En cas de conflit : **cahier des charges** (`data/cahier_des_charges.md`, non versionné) > **ce fichier** > **consigne en cours**.
> Si une consigne contredit l'un des deux premiers, arrête-toi et signale-le. Ce fichier n'est modifié qu'à la demande de Saliou.

## 0. Qui fait quoi

| Acteur | Rôle |
|---|---|
| Saliou | Seul décideur. Valide les règles de nettoyage et les choix de méthode. Doit pouvoir expliquer et modifier chaque ligne en soutenance. |
| Pilotage (chat Claude) | Rédige les consignes dans `docs/consignes/`, vérifie les résultats, explique le code. |
| Exécution (Claude Code, rôle par défaut) | Une consigne à la fois : code, tests, documentation, compte rendu. |
| Relecture (nouvelle session Claude Code) | Seulement si Saliou écrit « Relecture » (§12). Ne modifie ni le code ni les tests. |

### Déroulé d'une consigne
1. Lire `docs/planning.md`, `docs/decisions.md`, `git log --oneline`, puis la consigne en entier.
2. Dire en quelques lignes, en français simple, ce que tu vas faire et pourquoi.
3. Faire **uniquement** ce qui est demandé. En cas d'ambiguïté, demander avant de coder.
4. Exécuter le code de bout en bout et lancer `pytest`.
5. Rendre compte (§11). Commit et push **après le OK de Saliou**.

## 1. Le projet
- Application web multi-utilisateurs pour Kalpé Finance (entreprise fictive) : importer des relevés Wave, Orange Money et banque (simulés), classer les dépenses, apprendre des corrections, prévoir le budget du mois suivant.
- Projet individuel noté sur 20. Dépôt public : https://github.com/saliou489/kalpe-finance-seye-serigne-saliou
- Objectif : terminé le vendredi 1er janvier 2027. Échéance : dimanche 3. Soutenance : lundi 4 à 8 h (5 min de démonstration, 5 min de questions). Planning : `docs/planning.md`.
- Barème : données 3, catégorisation 4, correction apprise 2, prévision 3, application 4, ingénierie 2, restitution 2. Un volet que Saliou ne sait pas expliquer vaut 0.

## 2. Ce que tu ne tranches jamais seul
Règle de nettoyage (corriger, exclure, conserver), clé de doublon, choix du modèle et de la méthode de prévision, seuil d'alerte, traitement des variantes de libellé, versionner ou non le modèle entraîné.
Proposer les options et ta recommandation dans `docs/decisions.md` (entrée `D-NN`, statut « proposée »). Seul Saliou la passe à « validée ».

## 3. Exigences (toutes obligatoires)
- EF1 inscription, connexion, déconnexion ; mot de passe haché ; page privée => redirection.
- EF2 cloisonnement : A reçoit 403 ou 404 sur une transaction de B.
- EF3 les fichiers de `exports_bruts/` s'importent sans retouche ; lignes rejetées listées avec leur motif.
- EF4 pas de doublon : mars, présent dans les deux fichiers Wave, ne compte qu'une fois.
- EF5 chaque transaction importée a une catégorie et un score de confiance, visibles.
- EF6 la correction d'un commerce s'applique à l'opération suivante, pour cet utilisateur seulement.
- EF7 prévision du mois suivant par catégorie et au total, avec ses limites expliquées.
- EF8 dépenses par mois et catégorie, filtres de période, alerte si un plafond est dépassé ou va l'être.

Techniques : PostgreSQL avec clés étrangères, contraintes d'unicité et index (utilisateur, date) ; modèles entraînés par un script, sauvegardés puis chargés par l'application, graine fixée ; import de 1 000 lignes, catégorisation comprise, en moins de 10 s ; requêtes paramétrées (ORM, jamais de SQL assemblé à la main) ; secrets hors du dépôt, `.env.example` fourni ; au moins 8 tests pytest (3 imports, doublons, cloisonnement, correction apprise) ; application lancée en 5 commandes au plus depuis un clone (sinon le volet Application, 4 points, vaut 0).

## 4. Choix techniques
- **Django 5.2 LTS** (`>=5.2.8,<6`), pas la 6.x qui exige Python 3.12 alors que le cahier annonce 3.11 ou plus.
- Interface en gabarits Django, plus quelques adresses JSON `/api/...` (le cahier parle d'une « application web et API »).
- PostgreSQL et l'application dans Docker Compose (`name: kalpe-finance`), image Python 3.12.
- pandas, scikit-learn, pytest + pytest-django.
- `requirements.txt` en versions exactes (`==`), installables de Python 3.11 à 3.14 (PC de Saliou). Justifier chaque nouvelle bibliothèque.
- Démarrage visé : cloner, `cd`, copier `.env.example` en `.env`, placer le zip dans `data/`, `docker compose up`. Le conteneur prépare la base et crée le compte de démonstration.

## 5. Arborescence
- `app/` application Django (comptes, imports, transactions, tableau de bord)
- `ml/` nettoyage, entraînement, prévision, rejeu des corrections
- `notebooks/` exploration et analyse d'erreurs (ils importent le code, ils ne le dupliquent pas)
- `tests/`
- `predictions/` les 3 CSV notés
- `docs/` `consignes/`, `revues/`, `decisions.md`, `planning.md`, `rapport.md` puis `rapport.pdf`
- `data/` données et sujet, **jamais versionnés**

## 6. Architecture (schéma du cahier)
Relevés CSV → **import** (un lecteur par format, dates et montants normalisés, doublons écartés) → **catégorisation** (corrections de l'utilisateur d'abord, puis modèle, avec score) → **PostgreSQL** (accès filtré par utilisateur) → **prévision** (agrégats mensuels) → **application web** (tableau de bord, alertes, correction). Une correction agit tout de suite, sans réentraînement.

## 7. Données : faits vérifiés et pièges
- Formats : `data/kalpe_datasets/README.md`. Toujours préciser l'encodage (Orange Money : cp1252 ; banque : UTF-8 avec BOM ; le reste : UTF-8).
- Les deux fichiers Wave d'un utilisateur ont les mêmes `Transaction ID` en mars (vérifié sur U0601 à U0603). Orange Money a une référence. **La banque n'a aucun identifiant** : deux lignes identiques d'un même fichier sont deux opérations distinctes.
- Les utilisateurs de démonstration (U0601 à U0610) n'ont **aucun plafond** dans `budgets.csv` : l'application doit permettre d'en saisir, sinon EF8 ne se démontre pas.
- Les corrections concernent 221 utilisateurs du train, aucun du test.
- Le train contient des anomalies volontaires : les chercher, les compter par du code, justifier chaque traitement (1,5 point).
- L'exploration doit donner **au moins 3 constats utiles au client** (1 point).

## 8. Évaluation automatique et méthode

| Fichier dans `predictions/` | Colonnes | Lignes | Tous les points | Points partiels |
|---|---|---|---|---|
| `categories_test.csv` | transaction_id,categorie_predite | 64465 | F1 macro >= 0,92 | 0,88 / 0,80 / 0,70 |
| `corrections_rejeu.csv` | transaction_id,categorie_proposee | 7023 | taux >= 0,90 | 0,70 |
| `budget_juillet_2026.csv` | user_id,categorie,montant_prevu | 6240 | WAPE <= 0,56 | 0,61 |

CSV à virgules, UTF-8. Une valeur vide, une ligne absente ou une clé en double fait perdre les points : un test le vérifie.
- Catégorisation : baseline par mots-clés d'abord, puis modèle appris ; validation **par utilisateur** (GroupKFold) ; matrice de confusion ; au moins 20 erreurs analysées.
- Rejeu : ordre de `date_correction`, avec les seules corrections **antérieures** du même utilisateur. Première correction d'un couple (initiale, corrigée) : écrire `categorie_initiale`. Gérer casse, accents, abréviations, fautes de frappe.
- Prévision : juillet 2026, 520 utilisateurs x 12 catégories de dépense ; au moins 2 méthodes comparées sur 3 mois passés sans utiliser le futur ; effet des fêtes et des montants aberrants expliqué.
- Aucun chiffre inventé ni recopié à la main. Un mauvais score est rapporté tel quel.

## 9. Code, tests, documents
- Simple et lisible, sans sur-ingénierie. Commentaires et docstrings courts en français qui disent **pourquoi**. Noms alignés sur les colonnes des données.
- Constantes (graine, chemins, seuils) dans un seul module de configuration. `pathlib`, chemins relatifs. Le dossier du PC contient un accent et des espaces : mettre les chemins entre guillemets.
- Tests écrits le jour même. Un test qui échoue ne se corrige jamais en modifiant le test pour qu'il passe.
- `docs/rapport.md` avance à chaque consigne : audit, choix de modélisation, résultats comparés à la baseline, analyse d'erreurs, limites et pistes (PDF final : 8 pages au maximum).
- `README.md` : installation, lancement, compte de démonstration, déclaration des outils d'IA (outil, usage, parties concernées).

## 10. Git (l'historique est noté)
- Branche `main`, petits commits. Message en français préfixé par la consigne (`C01: audit des données`), terminé par la ligne `Co-Authored-By: Claude …` (déclaration de l'IA).
- Avant chaque commit : `git config user.email` doit afficher `231856072+saliou489@users.noreply.github.com` (sinon GitHub refuse le push), et `git status` ne doit montrer ni `data/`, ni `.env`, ni zip.
- Au moins 12 commits sur au moins 6 jours. Jamais de `push --force`, de réécriture de l'historique ni de date modifiée.
- Étiquettes : `v0.1` (28/12), `v0.5` (correction apprise), `v1.0` seulement quand tout est vérifié.
- Jamais dans Git, même dans un ancien commit : `data/`, transactions_train.csv, le zip, le sujet, `.env`, un mot de passe, un relevé réel.
- Si `git` ou `pip` échoue pour une raison réseau : le signaler (Saliou a parfois besoin de WARP), sans contournement.

## 11. Compte rendu de fin de consigne
1. Fait (3 à 6 puces)
2. Fichiers créés ou modifiés
3. Vérifications : commandes lancées et résultats réels (tests réussis / total)
4. Chiffres clés, chacun avec une phrase d'explication
5. Décisions en attente (options et recommandation)
6. Écarts et problèmes
7. Deux questions que le jury pourrait poser sur ce code, avec la réponse courte

## 12. Session de relecture
Deux points de contrôle : après EF1 à EF4 (avant `v0.1`) et avant `v1.0`. L'exécution est à l'arrêt pendant la relecture.
Chercher ce qui coûte des points : cloisonnement, fuites (validation par utilisateur, futur dans la prévision ou le rejeu), format des 3 CSV, secrets ou données dans Git, installation depuis un clone neuf, code difficile à expliquer.
Écrire seulement `docs/revues/RVxx.md` : verdict, bloquants (`fichier:ligne`, pourquoi, correction proposée), à améliorer, vérifié et correct.
