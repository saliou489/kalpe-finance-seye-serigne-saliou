# C04 : Django, PostgreSQL, schéma et comptes (EF1, EF2)

## Objectif
Une application qui démarre avec Docker, une base cohérente, des comptes, et la preuve que A ne voit jamais les données de B.
Pas d'import de fichiers (C05), pas de modèle, pas de tableau de bord, pas de saisie de plafond.

## 1. Mise en place
- `app/manage.py`, `app/kalpe/` (réglages), `app/comptes/`, `app/depenses/`. Le paquet `ml/` reste importable depuis l'application.
- `docker-compose.yml` (`name: kalpe-finance`) : PostgreSQL avec contrôle de santé et volume, puis l'application (image Python 3.12) qui attend la base. Le port de PostgreSQL n'est pas publié ; celui de l'application se change dans `.env` (8000 par défaut).
- Au démarrage : migrations, fichiers statiques, comptes de démonstration, puis serveur. Relancer ne casse rien et ne crée pas de doublon.
- `.env.example` permet de démarrer tel quel ; ses valeurs sont signalées comme réservées à la démonstration. Sans `SECRET_KEY`, l'application refuse de démarrer avec un message clair. `DEBUG` désactivé par défaut.
- Fichiers statiques locaux, **aucun CDN** : la soutenance peut se faire sans Internet.
- `.gitattributes` : `*.sh` en fins de ligne LF, sinon le script de démarrage échoue dans le conteneur sous Windows. `.dockerignore` : `data/`, `.venv`, `.git`, `.env`.
- `TIME_ZONE = "Africa/Dakar"`, `LANGUAGE_CODE = "fr"`.
- PostgreSQL partout, tests compris : pas de SQLite. Versions exactes, chaque nouvelle bibliothèque justifiée d'un commentaire.

## 2. Schéma
Modèle utilisateur propre au projet dès la première migration, même s'il n'ajoute rien : le changer après coup est très lourd.

| Table | Contenu | Contraintes |
|---|---|---|
| Categorie | code (clé primaire), libellé, type (depense, neutre, revenu) | les 15 codes sont chargés par une migration |
| Import | utilisateur, source, nom du fichier, date, nombres de lignes ajoutées, doublons, rejetées | index (utilisateur, date) |
| LigneRejetee | import, numéro de ligne, contenu, motif | |
| Transaction | utilisateur, import (facultatif), source, référence d'origine (vide pour la banque), `cle_doublon`, `date_heure`, libellé, libellé normalisé, type d'opération (facultatif), montant, sens, catégorie, score de confiance, origine de la catégorie (modèle, correction, règle) | unique (utilisateur, source, `cle_doublon`) ; index (utilisateur, date) ; montant > 0 ; score vide ou entre 0 et 1 |
| Correction | utilisateur, transaction, libellé normalisé, catégories initiale et corrigée, date | index (utilisateur, libellé normalisé) |
| Plafond | utilisateur, catégorie, montant mensuel | unique (utilisateur, catégorie) ; montant > 0 |

- Contraintes posées **dans la base**, pas seulement dans les formulaires.
- Une catégorie utilisée ne peut pas être supprimée.
- Ne pas décider comment se calcule `cle_doublon` : c'est l'objet de C05.
- Le type d'opération est facultatif, car les relevés Wave et banque ne le donnent pas. La banque ne donne pas non plus l'heure.

## 3. Comptes (EF1)
- Inscription, connexion, déconnexion (en POST) avec les outils de Django, sans réécrire le hachage ni les sessions. Messages en français.
- Toute page est privée sauf inscription et connexion : visiteur redirigé vers la connexion. L'exigence de connexion s'applique par défaut, pour qu'une page ajoutée plus tard ne soit pas ouverte par oubli.
- Deux comptes de démonstration, pour montrer le cloisonnement, avec quelques transactions fictives chacun. Identifiants dans le README, comme le demande le cahier.

## 4. Cloisonnement (EF2)
- **Un seul point d'accès** aux données d'un utilisateur (par exemple `Transaction.objects.pour(utilisateur)`), utilisé par toutes les vues.
- Liste des transactions paginée, page de détail, et les mêmes en JSON : `/api/transactions/` et `/api/transactions/<id>/`.
- Transaction de B demandée par A : **404**, la même réponse que si elle n'existait pas. Visiteur sur `/api/` : 401 en JSON.

Interface sobre et propre : une page de base, un menu, une feuille de style. Le tableau de bord viendra jeudi.

## 5. Tests
Avec PostgreSQL, par `docker compose exec` : mot de passe haché en base ; page privée redirigée ; déconnexion ; 404 pour la transaction de B, en page **et** en JSON ; liste sans aucune ligne de B ; chaque contrainte d'unicité refusée par la base ; montant nul refusé ; démarrage lancé deux fois sans doublon. Les tests de `ml/` passent toujours.

## 6. Livrables
- `README.md` : installation en 5 commandes au plus, comptes de démonstration, commande des tests, déclaration d'IA.
- `docs/schema.md` : diagramme Mermaid des tables et 5 lignes d'explication.
- `docs/rapport.md` : section « Architecture et schéma », 8 lignes au maximum.
- `docs/planning.md` : cocher le 27/12.

## 7. Vérification à faire vraiment
`docker compose down -v`, puis démarrage en suivant **mot à mot** le README, dans une copie propre du dépôt, avec `-p kalpe-essai` et un autre port. Se connecter aux deux comptes. Tout supprimer ensuite, sans toucher aux conteneurs des autres projets.

## 8. Commits (après le OK de Saliou)
1. `C04: Docker, PostgreSQL et schéma`, avec cette consigne et `docs/decisions.md`
2. `C04: comptes et cloisonnement`

## 9. Compte rendu
Format du §11 de `CLAUDE.md`, en commençant par : comment lancer l'application, et ce que Saliou doit voir à l'écran.
