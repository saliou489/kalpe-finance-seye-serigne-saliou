# Rapport Kalpé Finance

## Audit des anomalies

L'audit (`python -m ml.audit`) applique une fonction testée par contrôle ; le détail chiffré est dans `docs/audit_anomalies.md`. Au moins une anomalie touche 48 597 des 423 495 lignes du train (11,5 %).

- **Les plus gênantes** : 399 montants 100 fois trop grands, soit 9,0 % des dépenses pour 0,09 % des lignes ; au moins 4 208 étiquettes suspectes ; 4 193 lignes copiées.
- **Incomplètes** : 8 459 catégories et 2 116 libellés manquants.
- **De forme** : 16 934 écritures de `source`, 12 688 dates JJ/MM/AAAA, 1 696 montants négatifs.
- Les étiquettes fausses ne sautent pas aux yeux. Les corrections des utilisateurs et les types à catégorie unique donnent le même taux d'erreur : 1,4 %.
- Le test ne présente aucune des anomalies vérifiables sans catégorie, seulement des variantes de libellés : aucune de ses lignes n'est retirée.
- Traitement validé : corriger ce qui est certain, n'exclure que les copies, écarter du seul entraînement les lignes sans catégorie ou sans libellé (`docs/decisions.md`, D-02 à D-10 et D-16).

## Nettoyage

`python -m ml.nettoyage` applique les décisions D-02 à D-10 et D-16, une fonction testée par règle ; le détail est dans `docs/nettoyage.md`. L'ordre compte : la catégorie est corrigée avant le montant, car une erreur de facteur 100 se juge par rapport à la catégorie. Les valeurs d'origine et la règle appliquée restent dans le fichier. Une catégorie fausse dont la bonne valeur reste inconnue est vidée, et la dépense est conservée pour la prévision.

| | Lignes | Catégories impossibles | Sans catégorie | Sans libellé | Montants x 100 | Utilisables pour apprendre |
|---|---|---|---|---|---|---|
| Avant | 423 495 | 3 348 | 8 459 | 2 116 | 399 | 412 958 (copies et erreurs comprises) |
| Après | 419 302 | 0 | 6 686 | 2 069 | 0 | 410 577 |

Limite : 20 lignes sans catégorie gardent un montant suspect, à revoir quand le modèle les aura classées.

## Constats pour le client

Dépenses étudiées : 361 852 lignes, 3 364 millions de FCFA (`python -m ml.exploration`). Ne sont pas comptés 6 686 débits sans catégorie (91 millions). Données simulées : un lien n'est pas une cause prouvée.

| Constat | Chiffres | Conséquence pour l'application |
|---|---|---|
| **L'argent est éparpillé** | 513 utilisateurs sur 520 paient avec 4 moyens. Wave ne porte que 52,8 % des dépenses, Orange Money 32,9 %, la banque 8,8 %, les espèces 5,5 % | Import des 3 formats dans une seule vue (EF3) ; les espèces, sans relevé, restent hors de portée |
| **Les dépenses montent les mois de fête** | Par rapport aux mois voisins : Korité +18 % les deux années, Magal +11 % et +13 %, Tabaski +11 % (2025) et +40 % (2026). FAMILLE et HABILL montent le plus à la Korité et à la Tabaski | Prévision qui tient compte du calendrier (EF7) |
| **Les plafonds sont souvent dépassés** | Au moins un dépassement dans 94,0 % des couples utilisateur et mois, mais 37,1 % pour un plafond donné (EDUC 25,6 % à FACTURE 44,1 %) | Alerte avant le dépassement, par catégorie (EF8) |

Tabaski 2025 tombe le 7 juin : la hausse se partage entre mai et juin. Sur ces deux mois, comparés à avril, elle est de 20,3 %, contre 21,8 % en 2026. Le taux de 94 % tient aussi aux plafonds eux-mêmes : environ 7 par personne, fixés presque au niveau de la dépense moyenne (médiane 1,08 fois).

## Catégorisation

Détail dans `docs/evaluation_categorisation.md` et `notebooks/02_categorisation.ipynb`. Validation par utilisateur (GroupKFold, 5 groupes), sans fuite : la règle du libellé, le vocabulaire et le modèle sont réappris dans chaque groupe.

| F1 macro | Baseline, mots-clés | Modèle |
|---|---|---|
| Utilisateurs jamais vus | 0,866 | **0,956** |
| Et 22 % de commerces jamais vus, comme dans le test | 0,866 | **0,939** |

- **Modèle** (D-17) : régression logistique sur des morceaux de mots, des mots, le montant et le sens. Le type d'opération n'apporte rien et manque dans les relevés Wave et banque. Garder les petits numéros (D-16) fait gagner 0,025.
- **Erreurs** (4,0 % des lignes) : envoi sans motif 42 %, commerce à plusieurs activités 32 % (« Station Shop Baobab » : carburant ou repas), nom déformé 14 %, étiquette sans doute fausse 12 %. Dans près de trois cas sur quatre, l'information manque : seule la correction de l'utilisateur peut trancher.
- **Score de confiance** : fiable au-dessus de 0,8 ; trop optimiste en dessous (54 % annoncés, 46 % de bonnes réponses).
- **Étiquettes retirées** : ces scores ne comptent pas 1 580 étiquettes jugées fausses, dont la bonne valeur est inconnue. En les comptant, 0,956 devient 0,951 et 0,939 devient 0,934.
- **Limites** : un commerce inconnu au nom sans indice (« Mariama Business 3 ») est deviné ; FACTURE, FRAIS, RETRAIT, REVENU et TELECOM semblent parfaites car leur étiquette est déduite du type.

### Dans l'application

- **Import** : une seule fonction classe tout le relevé, puis PostgreSQL enregistre catégorie, score et origine. Les 1 915 opérations des 40 relevés sont classées ; 137 (7,2 %) ont un score sous 0,8 et portent la mention « à vérifier » (D-19).
- **Durée**, sur le PC de développement : 1 000 lignes en 0,4 à 1,3 s selon la charge, premier import et catégorisation compris. Le modèle se charge au démarrage, en 6 s environ ; le serveur occupe environ 330 Mo.
- **Panne** : sans modèle, l'import continue, les opérations restent « Non classée » et sont classées au démarrage suivant.
- Limite : un envoi sans motif est classé d'après son seul montant. Chez U0601, « Transfert à Aminata T. » va en Famille pour 49 500 F et en Logement pour 105 500 F, les deux « à vérifier ».

## Correction apprise

Une correction retient le **commerce**, pas la catégorie (`ml/preferences.py`, D-20) : deux noms se ressemblent à 0,85 au moins, avec les mêmes petits numéros et le même sens, débit ou crédit (D-23). Le rejeu noté et l'application utilisent la même fonction, sans réentraînement.

- **Rejeu** (`python -m ml.rejouer`) : **98,33 %** des 6 638 lignes comptées, avec les seules corrections antérieures du même utilisateur ; 72,70 % avec un nom strictement identique. Les 111 erreurs sont des commerces non reconnus, jamais une mauvaise catégorie : surtout des abréviations (« Bouc. Gued. ») et des premières visites.
- **Seuil** : à 0,75, 99,05 % mais 774 opérations touchées à tort sur 167 739 ; à 0,85, 78 ; à 0,95, 94,23 % et une seule.
- **Raccourci écarté** : déduire la réponse de la catégorie initiale donne 100 % au rejeu, mais corriger un restaurant déplacerait tous les restaurants.
- **Application** : effet dès l'import suivant, pour cet utilisateur seulement. Pour le passé, elle propose et l'utilisateur décide (D-21). 1 000 lignes avec 100 corrections : 3 à 4 s.
- **Limites** : deux noms courts et proches se confondent (« Taxi Ka », « Taxi Kane ») ; un envoi n'est reconnu qu'au libellé identique, ce que le rejeu ne mesure pas. L'import ralentit avec le nombre de commerces corrigés : 1 000 libellés tous différents demandent 3,4 s avec 94 commerces, mais 11,1 s avec 431 (mesure de la relecture 2), au-delà des 10 s visées ; dans les données fournies, personne ne dépasse 88 corrections.

## Prévision

Détail dans `docs/evaluation_prevision.md` et `notebooks/03_prevision.ipynb`. Chaque mois est prévu avec les seuls mois d'avant.

| WAPE (plus bas = mieux) | Moyenne 3 mois | Moyenne 12 mois | Médiane | **Médiane et effet du mois** (D-25) |
|---|---|---|---|---|
| Avril, mai, juin 2026 | 0,623 | 0,559 | 0,526 | **0,517** |
| 12 derniers mois | 0,616 | 0,557 | 0,525 | **0,518** |

- **Fêtes** : l'effet du mois aide surtout ces mois-là (0,499 contre 0,527 pour la médiane). Il se trompe quand la fête change de mois : la Tabaski de juin 2025 gonfle à tort juin 2026. Le Magal du 2 août 2026 n'est pas ajouté à juillet (D-12).
- **Montants 100 fois trop grands** : remis dans l'historique, ils coûtent 0,058 à la moyenne de 3 mois, rien à la médiane, 0,010 à la méthode retenue.
- **Presque imprévisibles** : SANTE, EDUC et FRAIS (WAPE d'environ 1), absentes environ un mois sur deux ou plus. La somme des catégories est donc trop basse ; l'application prévoit le total à part et affiche l'écart en « Imprévus » (D-26).
- **Limite** : avec 6 mois de relevés, comme les comptes de démonstration, le WAPE moyen monte à 0,546 ; avec 3 mois, à 0,593.

## Tableau de bord et alertes

La page d'accueil montre le dernier mois des relevés, et non celui du jour : total, écart avec la période d'avant, dépenses par catégorie face au plafond, évolution par mois. Sans relevés plus anciens, ou après la dernière opération, elle le dit au lieu d'afficher un pourcentage trompeur.

- **Alertes** (D-27), une par catégorie : « dépassé », « presque atteint » dès 80 %, « risque le mois prochain » si la prévision passe le plafond. Une seule fonction les calcule, pour la page et l'API.
- **Plafonds** (D-28) : proposés à partir de la prévision plus 10 %, enregistrés seulement par l'utilisateur.
- **« Il vous reste X F »**, ou « Dépassé de X F » : la même soustraction sert aux alertes, au tableau de bord et à la page des plafonds.
- **Graphique des mois** : la Korité, la Tabaski et le Magal sont écrits sur le mois où l'on dépense pour eux, avec la règle du constat 2. Le mois prévu est hachuré. Il ne porte pas de fête, car la prévision n'en ajoute pas (D-12).
- **Durée** : 0,1 s environ avec 5 000 opérations, sur le PC de développement ; PostgreSQL fait les additions.
- **Limite mesurée** : avec les plafonds proposés, les 10 utilisateurs de démonstration voient 67 alertes en juin 2026 (5 à 10 chacun), dont 50 dépassements. Une médiane est dépassée environ un mois sur deux. La page montre donc les 3 plus graves et replie les autres (D-30).

## Architecture et schéma

L'application Django et PostgreSQL tournent dans deux conteneurs ; `docker compose up` crée les tables, les 15 catégories et deux comptes de démonstration. Le schéma est dans `docs/schema.md`.

- **Règles dans la base** : un doublon, un montant nul ou un score hors de 0 à 1 sont refusés par PostgreSQL, même si le code se trompe.
- **Cloisonnement** : les vues lisent les données par un seul point d'accès, `pour(utilisateur)`. La transaction d'un autre donne 404, comme si elle n'existait pas.
- **Privé par défaut** : toute nouvelle page exige la connexion, sauf mention contraire.
- Limite : le cloisonnement est assuré par l'application, pas par PostgreSQL ; un test le vérifie en page et en JSON.
- **Interface** (D-31) : une colonne sur téléphone, deux sur tablette, la grille complète sur ordinateur, avec un mode nuit. Une seule feuille de style et un petit script, sans rien charger d'Internet ; sans JavaScript, tout fonctionne sauf le mode nuit. Une alerte ou une erreur porte toujours un mot, jamais une couleur seule.
- **Transactions** (D-31) : recherche d'un commerce sans tenir compte des majuscules ni des accents, ajoutée aux filtres, et export CSV de la liste affichée. Un libellé qui commence par `=`, `+`, `-` ou `@` est neutralisé, sinon un tableur l'exécuterait comme une formule.
- **« Annuler »** après « Oublier » une correction : refusé si l'utilisateur a corrigé le même commerce depuis, car son dernier choix l'emporte.

## Import des relevés

Un lecteur par format, testé sans base. Le format se reconnaît aux noms de colonnes et à l'encodage, jamais au nom du fichier.

- **Résultat** sur les 40 fichiers fournis (10 utilisateurs) : 2 087 lignes lues, 1 915 opérations, 172 doublons, tous en mars, aucun rejet. Un second import n'ajoute rien.
- **Rejets** : une ligne fausse est écartée avec son numéro et son motif, le reste du fichier est importé. Rien n'est arrondi ni deviné. Une opération datée après le jour de l'import est rejetée aussi (D-15).
- **Doublons** : l'identifiant du relevé pour Wave et Orange Money ; pour la banque, qui n'en a pas, date, libellé, montant, sens et rang parmi les lignes identiques (D-13). PostgreSQL les écarte lui-même, même si deux imports passent en même temps.
- **Durée** : 1 000 lignes en 0,3 s environ sur le PC de développement, sans la catégorisation.
- Limite de D-13 : si deux relevés bancaires coupent une même journée, deux achats identiques répartis entre eux reçoivent le même rang ; le second est pris pour un doublon.
- Limite pour Wave et Orange Money : seul l'identifiant est comparé. Une ligne de même identifiant mais de contenu différent est comptée comme doublon, sans signalement ; la première importée est gardée. Aucun cas parmi les 172 doublons fournis.
