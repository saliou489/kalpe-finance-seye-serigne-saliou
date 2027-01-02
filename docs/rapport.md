# Kalpé Finance : suivre, classer et prévoir ses dépenses

**Serigne Saliou Seye**, L3 ISD, BEM TECH, 2026-2027. Projet individuel, enseignant : M. Badji.
Dépôt : <https://github.com/saliou489/kalpe-finance-seye-serigne-saliou>

## 1. Résumé

Au Sénégal, une même personne paie avec Wave, Orange Money, sa banque et des espèces. Aucun de ces services ne montre l'ensemble. Kalpé Finance, entreprise fictive, demande une application qui réunit les relevés, classe chaque dépense, apprend des corrections et prévoit le budget du mois suivant.

Le projet livre une application web Django avec PostgreSQL, qui se lance avec Docker en quatre commandes. Elle importe les trois formats de relevé, donne à chaque opération une catégorie et un score de confiance, retient les corrections, prévoit le mois suivant et alerte quand un plafond est dépassé ou va l'être. Les données sont simulées.

| Résultat noté | Obtenu | Demandé | Point de comparaison |
|---|---|---|---|
| Catégorisation, F1 macro | **0,956** | 0,92 ou plus | 0,866 (mots-clés) |
| La même, commerces nouveaux | **0,939** | 0,92 ou plus | 0,866 (mots-clés) |
| Correction apprise, taux au rejeu | **98,33 %** | 90 % ou plus | 72,70 % (nom identique) |
| Prévision, WAPE | **0,517** | 0,56 ou moins | 0,623 (moyenne de 3 mois) |

- **F1 macro** : note de 0 à 1 qui compte les oublis et les erreurs de chaque catégorie, puis fait la moyenne des 15 catégories, chacune pesant autant.
- **WAPE** : somme des écarts entre prévu et réel, divisée par la somme des dépenses. Plus il est bas, mieux c'est.

Le F1 et le WAPE sont **mesurés en validation**, sur des utilisateurs ou des mois que la méthode n'avait pas vus. La note du test et celle de juillet 2026 ne sont pas connues. Pour le rejeu, 7 023 corrections sont fournies et 6 638 sont comptées : selon la règle du cahier des charges, la première correction de chaque couple (catégorie de départ, catégorie corrigée) d'un utilisateur ne compte pas, car rien ne permet de la deviner.

Dans la suite, « D-06 » renvoie à une décision de `docs/decisions.md`.

## 2. Données

### Audit des anomalies

Chaque contrôle est une fonction testée (`python -m ml.audit`). Au moins une anomalie touche 48 597 des 423 495 lignes d'entraînement (11,5 %). Détail : `docs/audit_anomalies.md`.

| Anomalie | Lignes | Traitement | Pourquoi |
|---|---|---|---|
| Montant 100 fois trop grand | 399 | Diviser par 100 | 9,0 % des dépenses (D-06) |
| Étiquette suspecte | 4 208 | Corriger ou vider | Erreur pour le modèle (D-09) |
| Ligne copiée | 4 193 | Exclure la copie | Comptée deux fois (D-02) |
| Catégorie manquante | 8 459 | Hors apprentissage | La dépense a bien eu lieu (D-07) |
| Libellé manquant | 2 116 | Hors apprentissage | Le montant reste utile (D-08) |
| Écriture de la source | 16 934 | Corriger | Un seul sens possible (D-03) |
| Date JJ/MM/AAAA | 12 688 | Corriger | Date valide (D-04) |
| Montant négatif | 1 696 | Valeur absolue | Le sens est donné à part (D-05) |

- **Étiquettes fausses** : elles ne sautent pas aux yeux. Deux mesures séparées, les corrections des utilisateurs et les types d'opération à catégorie unique, donnent le même taux : 1,4 %. Les 4 208 lignes repérées sont donc un minimum.
- **Montants** : sur 8 256 salaires virés, 8 252 sont égaux au revenu déclaré et 4 valent exactement 100 fois ce revenu. Diviser par 100 est donc la bonne correction. Ces montants ne sont que 0,09 % des lignes.
- **Fichier de test** : aucune des anomalies vérifiables sans catégorie, seulement des variantes de libellés. Aucune ligne n'est retirée.
- **Hors apprentissage** : la ligne ne sert pas à entraîner le modèle, mais sa dépense compte dans la prévision.

### Nettoyage

`python -m ml.nettoyage` applique une fonction testée par règle. L'ordre compte : la catégorie est corrigée avant le montant, car un montant se juge par rapport à sa catégorie. Les valeurs d'origine et la règle appliquée restent dans le fichier.

| | Lignes | Catégories impossibles | Sans catégorie | Montants x 100 | Utiles pour apprendre |
|---|---|---|---|---|---|
| Avant | 423 495 | 3 348 | 8 459 | 399 | 412 958 |
| Après | 419 302 | 0 | 6 686 | 0 | 410 577 |

### Trois constats pour le client

Ils portent sur 361 852 dépenses, soit 3 364 millions de FCFA.

| Constat | Chiffres | Conséquence pour l'application |
|---|---|---|
| **L'argent est éparpillé** | 513 utilisateurs sur 520 paient avec 4 moyens. Wave : 52,8 % des dépenses, Orange Money 32,9 %, banque 8,8 %, espèces 5,5 % | Trois formats importés dans une seule vue |
| **Les fêtes coûtent cher** | Face aux mois voisins : Korité +18 % les deux années, Magal +11 % et +13 %, Tabaski +11 % en 2025 et +40 % en 2026 | Prévision qui tient compte du mois |
| **Les plafonds sont souvent dépassés** | Un plafond donné est dépassé 37,1 % des mois. Un utilisateur en dépasse au moins un 94,0 % des mois | Alerte par catégorie, avant le dépassement |

<figure><img src="figures/constat_2_fetes.png" alt="Dépenses de chaque mois, en millions de FCFA. Les mois de fête, en bleu, dépassent leurs voisins." width="560"><figcaption>Figure 1. Dépenses par mois. En bleu, les mois où se prépare une fête.</figcaption></figure>

La Tabaski de 2025 tombe le 7 juin : la dépense se partage entre mai et juin. Sur ces deux mois, comparés à avril, la hausse est de 20,3 %, contre 21,8 % en 2026. Les deux années se ressemblent donc. Ces hausses coïncident avec les fêtes, ce qui ne prouve pas qu'elles en viennent.

## 3. Architecture et import

Relevés CSV → **import** → **catégorisation** → **PostgreSQL** → **prévision** → **pages web**. L'application et la base tournent dans deux conteneurs Docker. Au démarrage, l'application crée les tables, les 15 catégories et deux comptes de démonstration. Le schéma est dans `docs/schema.md`.

- **Règles dans la base** : PostgreSQL refuse un doublon, un montant nul ou un score hors de 0 à 1, même si le code se trompe.
- **Cloisonnement** : toutes les pages lisent les données par un seul point d'accès, `pour(utilisateur)`. La transaction d'un autre répond « Page introuvable » (404). Cette protection est dans l'application, pas dans PostgreSQL ; des tests la vérifient.
- **Privé par défaut** : toute nouvelle page exige la connexion, sauf mention contraire.
- **Tests** : 441 tests pytest. Sur une installation neuve, 432 réussissent et 9 sont sautés, car ils demandent les données ou les outils des notebooks ; lancés à part, ils réussissent aussi.

**Import.** Un lecteur par format. Le format se reconnaît aux colonnes, jamais au nom du fichier.

- **Résultat** sur les 40 relevés fournis : 2 087 lignes lues, 1 915 opérations, 172 doublons, tous en mars, aucun rejet. Un second import n'ajoute rien.
- **Doublons** : identifiant du relevé pour Wave et Orange Money. La banque n'en a pas : la clé réunit date, libellé, montant, sens et rang parmi les lignes identiques (D-13). Deux achats identiques le même jour restent donc deux achats.
- **Rejets** : une ligne fausse est écartée avec son numéro et son motif, et le reste du fichier est importé. Rien n'est deviné (D-14).
- **Durée** : 1 000 lignes importées et classées en 0,4 à 1,3 s sur le PC de développement, pour 10 s permises. Le modèle, lui, se charge une fois, au démarrage (6 s environ).

## 4. Catégorisation

**Baseline** : des règles de mots-clés (« pharmacie » → Santé), écrites en lisant une partie des données.

**Modèle retenu** (D-17) : une régression logistique. Elle lit des morceaux de 2 à 5 lettres, des mots entiers, le montant et le sens (débit ou crédit). Les morceaux de mots absorbent les fautes : « resaurant » ressemble encore à « restaurant ». Ce modèle est rapide, s'explique et donne un score de confiance. Le type d'opération n'apporte rien et manque dans deux formats de relevé : il n'est pas utilisé.

**Validation par utilisateur** (GroupKFold) : les utilisateurs sont répartis en 5 groupes, et chaque groupe est classé par un modèle qui ne l'a jamais vu. Le vocabulaire et les règles de nettoyage tirées des libellés sont réappris à chaque fois, pour ne rien laisser fuir.

| F1 macro | Baseline | Modèle |
|---|---|---|
| Utilisateurs jamais vus | 0,866 | **0,956** |
| Et 22 % de commerces jamais vus, comme dans le test | 0,866 | **0,939** |

- **Le second score est le plus honnête** pour le test, car 22 % de ses commerces fréquents n'existent pas dans l'entraînement.
- **Étiquettes retirées** : ces scores ne comptent pas 1 580 étiquettes jugées fausses, dont la bonne valeur est inconnue. En les comptant, on obtient 0,951 et 0,934.
- **Petits numéros** : « Groupe Kane » et « Groupe Kane 3 » sont deux commerces. Garder ces numéros fait gagner 0,025 (D-16).
- **Lecture prudente** : cinq catégories (factures, frais, retraits, revenus, téléphone) semblent parfaites, en partie parce que le nettoyage a déduit leur étiquette du type d'opération.

### Analyse d'erreurs

Le modèle se trompe sur 4,0 % des lignes de validation. 25 erreurs, tirées au hasard, ont été lues une par une ; toutes ont ensuite été réparties par des règles simples. La matrice de confusion est dans `notebooks/02_categorisation.ipynb`.

| Cause | Part | Exemple |
|---|---|---|
| Envoi sans motif | 41,6 % | « Transfert à Mariama T. » : pour quoi faire ? |
| Commerce à plusieurs activités | 32,4 % | « Station Shop Baobab » : carburant ou repas |
| Nom déformé | 14,1 % | « KEU RBABACAR » pour « Keur Babacar » |
| Étiquette sans doute fausse | 11,9 % | « dejeuner » étiqueté Alimentation, et non Restauration |

Dans près de trois cas sur quatre, l'information manque : un meilleur modèle n'y changerait presque rien, seul l'utilisateur peut trancher. La confusion la plus fréquente est un repas pris pour un transport (3 762 lignes).

**Score de confiance.** Au-dessus de 0,8, il est fiable. En dessous, il est trop optimiste : 54 % annoncés, 46 % de bonnes réponses. L'application affiche alors « à vérifier » (D-19). C'est le cas de 137 des 1 915 opérations des relevés fournis (7,2 %).

## 5. Correction apprise

Une correction retient le **commerce**, pas la catégorie entière (D-20). Deux noms désignent le même commerce s'ils se ressemblent à 0,85 au moins, avec les mêmes petits numéros et le même sens. Le rejeu noté et l'application utilisent la même fonction. L'effet est immédiat, sans réentraînement, et limité à l'utilisateur. Pour les opérations déjà importées, l'application propose et l'utilisateur décide (D-21).

**Rejeu** : 98,33 % des 6 638 lignes comptées, avec les seules corrections antérieures du même utilisateur. Les 111 erreurs sont des commerces non reconnus, souvent abrégés (« Bouc. Gued. »), jamais une mauvaise catégorie.

| Ressemblance exigée | Taux au rejeu | Opérations touchées à tort, sur 167 739 |
|---|---|---|
| 0,75 | 99,05 % | 774 |
| **0,85 (retenu)** | **98,33 %** | **78** |
| 0,95 | 94,23 % | 1 |

**Raccourci écarté** : déduire la réponse de la seule catégorie de départ donne 100 % au rejeu. Mais dans l'application, corriger un restaurant déplacerait tous les restaurants.

## 6. Prévision

Chaque mois est prévu avec les seuls mois d'avant. La méthode retenue (D-25) retire l'effet de chaque mois passé, prend la **médiane** de l'utilisateur pour la catégorie, puis remet l'effet du mois à prévoir.

| WAPE | Moy. 3 mois | Moy. 12 mois | Médiane | Médiane et effet du mois |
|---|---|---|---|---|
| Avril 2026 | 0,624 | 0,568 | 0,514 | **0,513** |
| Mai 2026 (Tabaski) | 0,572 | 0,545 | 0,551 | **0,512** |
| Juin 2026 | 0,672 | 0,565 | **0,513** | 0,527 |
| **Moyenne des 3 mois** | 0,623 | 0,559 | 0,526 | **0,517** |
| Moyenne sur 12 mois | 0,616 | 0,557 | 0,525 | **0,518** |

- **Fêtes** : l'effet du mois aide surtout ces mois-là (0,499 contre 0,527 pour la médiane seule). Il se trompe quand une fête change de mois : la Tabaski de juin 2025 gonfle à tort juin 2026. Le Magal du 2 août 2026 n'est pas ajouté à juillet, faute de preuve suffisante (D-12).
- **Montants aberrants** : remis dans l'historique, les montants 100 fois trop grands coûtent 0,058 à la moyenne de 3 mois, rien à la médiane et 0,010 à la méthode retenue.
- **Total** : une dépense rare a une médiane de 0, donc la somme des catégories est trop basse. L'application prévoit le total à part et affiche l'écart en « Imprévus » (D-26).

## 7. Application

La page d'accueil montre le dernier mois des relevés : total, écart avec la période d'avant, alertes, dépenses face aux plafonds et évolution par mois.

<figure><img src="figures/tableau_awa.png" alt="Tableau de bord du compte awa sur ordinateur : total, graphique des mois et trois alertes." width="490"> <img src="figures/telephone_awa.png" alt="Le même tableau de bord sur un téléphone." width="123"><figcaption>Figure 2. Tableau de bord du compte de démonstration <code>awa</code>, sur ordinateur et sur téléphone. Données inventées.</figcaption></figure>

- **Alertes**, une par catégorie (D-27) : « Dépassé », « Presque atteint » dès 80 %, « Risque le mois prochain » si la prévision passe le plafond. Un mot accompagne toujours la couleur.
- **Plafonds** (D-28) : l'application propose un montant tiré de la prévision, l'utilisateur décide. Chaque catégorie dit « Il vous reste X F » ou « Dépassé de X F ».
- **Trop d'alertes** : avec les plafonds proposés, les 10 utilisateurs de démonstration en auraient 67 en juin 2026. La page montre les 3 plus graves et replie les autres (D-30).
- **Transactions** : filtres, recherche sans tenir compte des accents, export CSV. Un libellé qui commence par `=` est neutralisé, sinon un tableur l'exécuterait.
- **Écrans** : téléphone, tablette et ordinateur, avec un mode nuit. Rien n'est chargé d'Internet.

## 8. Limites et pistes

**Limites qui comptent pour le client**

1. **Un envoi sans motif est deviné** d'après son montant, et un commerce inconnu sans indice d'après des noms voisins. En validation, 99,6 % des envois sans motif passent sous 0,8 : l'application les signale « à vérifier ».
2. **Les espèces n'ont pas de relevé.** Leurs dépenses restent hors de l'application.
3. **Les dépenses rares sont presque imprévisibles** : pour la santé, l'éducation et les frais, le WAPE est d'environ 1. Avec un historique court, la prévision est moins bonne : 0,546 avec 6 mois de relevés, 0,593 avec 3.
4. **Deux noms courts et proches se confondent** (« Taxi Ka », « Taxi Kane ») : corriger l'un peut reclasser l'autre.
5. **Un doublon peut être mal jugé** dans deux cas rares : deux relevés bancaires qui coupent la même journée, ou un même identifiant avec un contenu différent. Aucun cas de ce second type dans les relevés fournis.
6. **L'import ralentit avec les corrections** : 1 000 libellés tous différents demandent 3,4 s avec 94 commerces corrigés, mais 11,1 s avec 431, au-delà des 10 s visées. Dans les données fournies, personne ne dépasse 88 corrections.

**Pistes.** Leur gain n'est pas mesuré.

- **Connexion directe à Wave et Orange Money**, pour éviter l'import à la main. Non faite : le cahier des charges exclut les services réels et toute donnée financière réelle (D-11).
- **Réentraîner le modèle** avec les corrections des utilisateurs.
- **Accélérer l'import** quand les corrections sont très nombreuses.
- **Caler l'effet des fêtes sur leur date** plutôt que sur le mois, car elles avancent d'environ 11 jours par an.

**Usage de l'IA.** Le code, les tests et les documents ont été écrits avec Claude (Anthropic) à partir de consignes, et les règles et méthodes ont été validées par l'étudiant ; le détail est dans le `README.md`.
