# Décisions du projet

| N° | Date | Décision | Pourquoi | Statut |
|---|---|---|---|---|
| D-01 | 25/12/2026 | Django 5.2 LTS, gabarits Django et quelques adresses JSON `/api` | Comptes et protections fournis par Django ; la 6.x exige Python 3.12 ; le cahier parle d'une « application web et API » | validée |
| D-02 | 26/12/2026 | Copies de lignes : **exclure la copie**, garder l'original | Toutes les colonnes sont identiques, identifiant compris ; l'opération serait comptée deux fois | validée |
| D-03 | 26/12/2026 | `source` : **corriger** vers Wave, Orange Money, Banque ou Espèces | « WAVE  », « OM », « banque », « especes » n'ont qu'un sens possible | validée |
| D-04 | 26/12/2026 | Dates JJ/MM/AAAA : **corriger** vers le format unique, jour en premier | Date valide ; l'ordre des identifiants confirme la lecture. Seules les secondes sont perdues | validée |
| D-05 | 26/12/2026 | Montants négatifs : **corriger** par la valeur absolue | Le sens est déjà dans la colonne `sens`, toujours cohérente avec le type | validée |
| D-06 | 26/12/2026 | Montants 100 fois trop grands : **corriger** en divisant par 100, au-delà de 20 fois la médiane de l'utilisateur (options ci-dessous) | Des salaires valent exactement 100 fois le revenu déclaré | validée (option A) |
| D-07 | 26/12/2026 | Catégorie manquante : **exclure de l'entraînement, conserver pour la prévision** (options ci-dessous) | On n'apprend pas sans réponse, mais la dépense existe | validée (option A) |
| D-08 | 26/12/2026 | Libellé manquant : **exclure de l'entraînement, conserver pour la prévision** ; reprendre le libellé quand une correction le donne | Le montant et la catégorie restent bons ; le test n'a aucun libellé vide | validée |
| D-09 | 26/12/2026 | Étiquettes fausses : **corriger** quand la bonne catégorie est connue, sinon traiter comme manquante (options ci-dessous) | Environ 1,4 % des étiquettes sont fausses, mesuré de deux façons | validée (option A, seuil 95 %) |
| D-10 | 26/12/2026 | Variantes de libellés : **conserver** toutes les lignes ; retirer casse, accents, chiffres et espaces en trop pour comparer (options ci-dessous) | Le test contient les mêmes variantes : le modèle doit les supporter | validée |
| D-11 | 26/12/2026 | Connexion directe à Wave et Orange Money : **hors projet**. Citée dans le rapport (limites et pistes) et à la soutenance (évolution future) ; le tableau de bord s'inspire du suivi mensuel des dépenses de Wave | Le cahier exclut les API réelles et toute donnée financière réelle | validée |
| D-12 | 27/12/2026, tranchée le 29/12 | Fêtes dans la prévision : effet **par mois entier et par catégorie**. **Le Magal du 2 août 2026 n'est pas ajouté à juillet** | Dans les données, la hausse couvre tout le mois. Un seul précédent net d'une fête préparée le mois d'avant (Tabaski du 7 juin 2025). Essai du pilotage : ajouter la hausse à tort ferait passer le WAPE d'environ 0,53 à 0,57, au-dessus du seuil ; l'oublier à tort le laisse entre 0,52 et 0,57 | validée |
| D-13 | 27/12/2026 | Clé de doublon : Wave et Orange Money, **l'identifiant du relevé**. Banque, **date + libellé + montant + sens + rang** : le rang numérote les lignes identiques d'un même fichier | La banque ne donne aucun identifiant. Sans le rang, deux achats identiques le même jour n'en feraient plus qu'un. Limite : deux relevés bancaires dont l'un coupe une journée en deux | validée |
| D-14 | 27/12/2026 | Import : une ligne ambiguë (montant négatif quand le sens est donné à part, centimes, date absurde) est **rejetée avec son motif** | L'utilisateur voit le problème ; deviner le cacherait | validée |
| D-15 | 27/12/2026 | Import : une opération **datée dans le futur est rejetée** | Un relevé ne contient que des opérations passées ; une date fausse gênerait la prévision | validée |
| D-16 | 27/12/2026 | Libellés, **remplace la partie « chiffres » de D-10** : garder les nombres de 1 ou 2 chiffres, retirer les nombres de 3 chiffres ou plus et les téléphones masqués (« 78*****34 ») | Le petit numéro distingue deux commerces : « Groupe Kane » est ALIM, « Groupe Kane 3 » est LOISIR. F1 macro en validation par utilisateur : 0,935 sans, 0,958 avec (essai du pilotage) | validée |
| D-17 | 27/12/2026 | Modèle de catégorisation : **régression logistique** sur des morceaux de mots et des mots (TF-IDF), avec le montant et le sens ; **sans** le type d'opération ni la source | Rapide, explicable, donne un score de confiance. Le type n'apporte rien (0,957 avec ou sans) et manque dans les relevés Wave et banque | validée |
| D-18 | 27/12/2026 | Modèle entraîné : **le versionner** dans `modeles/`, une seule fois, quand il est définitif (options ci-dessous) | Sans lui, un clone ne sait rien classer (EF5), et les données ne sont pas dans le dépôt | validée (option A) |
| D-19 | 28/12/2026 | Score de confiance sous **0,8** : l'opération garde la catégorie du modèle, avec la mention **« à vérifier »** | Sous 0,8, le modèle n'a raison que 46 fois sur 100 en validation, et son score est trop optimiste. Au-dessus, il est fiable | validée |
| D-20 | 29/12/2026 | Correction apprise : reconnaître le **commerce** par la ressemblance de son nom, à partir de **0,85**, avec les mêmes petits numéros. Même méthode au rejeu et dans l'application | Essai du pilotage : 98,1 % au rejeu, 54 opérations touchées à tort sur 167 739. Écarté : appliquer la correction à toute la catégorie initiale. Ce raccourci donne 100 % au rejeu, mais reclasserait tous les commerces de la catégorie dans l'application | validée |
| D-21 | 29/12/2026 | Une correction s'applique **d'elle-même aux opérations suivantes** ; pour celles déjà importées du même commerce, l'application **propose** et l'utilisateur décide | EF6 demande l'effet sur l'opération suivante ; changer le passé sans prévenir surprendrait | validée |
| D-22 | 29/12/2026 | Correction apprise, **envois et transferts** : une personne (« Awa S. ») ou un numéro masqué ne se reconnaît qu'au **libellé identique**, motif compris. Un nom d'un seul mot (« taxi ») ne se cherche pas à l'intérieur d'un autre | « Transfert à Awa S. » et « Transfert à Awa D. » se ressemblent à 94 %. Le rejeu ne le mesure pas : ses 7 023 corrections sont toutes des paiements marchands | validée |
| D-23 | 29/12/2026 | Correction apprise : exiger aussi le **même sens**, débit ou crédit (options ci-dessous) | « VIR recu ETS SARR », un revenu, prendrait sinon la catégorie d'un achat chez « Ets Sarr » | validée (option A) |
| D-24 | 29/12/2026 | Nom court cherché dans le nom long : **lettre par lettre**, et non par mots entiers (options ci-dessous) | Un choix entre commerces retrouvés et opérations touchées à tort | validée (option A) |
| D-25 | 29/12/2026 | Prévision par catégorie : **médiane** des mois passés, une fois retiré l'effet de chaque mois, multipliée par l'effet du mois à prévoir | WAPE moyen d'avril à juin 2026 (essai du pilotage) : 0,637 pour la moyenne de 3 mois, 0,535 pour la médiane, 0,527 avec l'effet du mois. La médiane est la valeur qui réduit l'écart absolu, et elle résiste aux dépenses rares et aux montants aberrants | validée |
| D-26 | 29/12/2026 | Dans l'application, le **total** du mois est prévu à part, et l'écart avec la somme des catégories s'affiche en **« Imprévus »** | La somme des médianes est trop basse d'environ 19 %, car une dépense rare y vaut 0 ; le total prévu à part, de 6 % | validée |
| D-27 | 30/12/2026 | Alertes, **une par catégorie** : « dépassé » si la dépense du mois est au-dessus du plafond ; « presque atteint » à partir de 80 % ; « risque le mois prochain » si la prévision est au-dessus du plafond | EF8 demande une alerte quand un plafond « est dépassé ou va l'être ». Un message global s'afficherait presque tous les mois (94 % des cas, constat 3) | validée |
| D-28 | 30/12/2026 | Plafonds **fixés par l'utilisateur** ; l'application propose un montant tiré de sa prévision, modifiable | Les comptes de démonstration n'ont aucun plafond, et 12 cases vides découragent | validée |
| D-29 | 30/12/2026 | Tableau de bord, page d'accueil : total et écart avec la période d'avant, alertes, catégories face à leur plafond, évolution par mois, filtre de période | Critère d'EF8 ; présentation inspirée du suivi mensuel de Wave (D-11) | validée |
| D-30 | 30/12/2026 | Alertes trop nombreuses avec les plafonds proposés : montrer les **3 plus graves**, les autres repliées derrière un lien (options ci-dessous) | En juin 2026, les 10 utilisateurs de démonstration voient de 5 à 10 alertes chacun, 67 au total : trop pour être utiles | validée (option B) |
| D-31 | 31/12/2026 | Nouveau design (téléphone, tablette, ordinateur, mode nuit) et 4 ajouts : « Il vous reste », recherche, graphique des mois avec les fêtes, export CSV | Maquette choisie par Saliou. L'application doit se lire sur un téléphone, où sont Wave et Orange Money. Calculs, modèles, base et réponses JSON inchangés | validée |

## Options pour les vrais choix

**D-06, montants 100 fois trop grands**
- A. Diviser par 100 (**recommandé**) : garde l'opération avec un montant plausible.
- B. Exclure : simple, mais une dépense réelle disparaît, par exemple un loyer.
- C. Conserver : fausse les totaux et la prévision.
- Seuil : entre 15 et 30 fois la médiane, le nombre de lignes trouvées change peu, d'où 20. Limite : une petite dépense multipliée par 100 peut passer sous le seuil. La règle s'applique après D-07 et D-09, car elle a besoin de la catégorie.

**D-07, catégorie manquante**
- A. Reprendre la valeur donnée par une correction, sinon la catégorie unique du type d'opération (2 639 lignes récupérées au total) ; exclure les 5 747 autres de l'entraînement, puis les faire classer par le modèle pour la prévision (**retenu**).
- B. Exclure partout : simple, mais la prévision sous-estime les dépenses.
- C. Deviner avant l'entraînement : le modèle apprendrait ses propres suppositions.

**D-09, étiquettes fausses**
- A. Corriger, dans cet ordre : `categorie_initiale` d'une correction, catégorie unique du type, catégorie majoritaire du libellé si elle couvre **au moins 95 %** de ses lignes. Les autres incohérences deviennent des catégories manquantes (**retenu**).
- Seuil : 95 % et non 90 %, car certains commerces ont une vraie seconde activité (« Hyper Sahel » : ALIM, mais environ 4 % de HABILL). À 90 %, environ 165 lignes sans doute justes seraient modifiées, contre 27 à 95 %. `LIBELLE_MIN_PART` est à passer à 0,95 dans `ml/config.py`.
- B. Exclure toutes les lignes suspectes : simple, mais la prévision perd des dépenses.
- C. Conserver : le modèle supporte un peu de bruit, mais des salaires restent comptés en dépenses.
- Précaution : en validation, la catégorie majoritaire se calcule sur les seuls utilisateurs d'entraînement, sinon le score serait flatté.

**D-10, variantes de libellés**
- A. Normaliser, puis laisser le modèle comparer des morceaux de mots, ce qui absorbe fautes et abréviations (**recommandé**, à mesurer le 29/12).
- B. Corriger chaque faute avec un dictionnaire : plus long, et risque de confondre deux commerces.

**D-18, modèle entraîné (21,9 Mo, compressé)**
- A. Le versionner (**retenu**) : l'application classe dès le clone, sans données ni commande de plus. GitHub accepte jusqu'à 100 Mo par fichier. Mais chaque nouvelle version ajoute environ 22 Mo à l'historique, pour toujours : l'ajouter une fois, pas à chaque essai.
- B. L'entraîner à l'installation : dépôt léger, mais il faut les données, le nettoyage et l'entraînement avant de pouvoir classer. Le démarrage devient plus long et plus fragile, or une application qui ne démarre pas vaut 0 sur 4.
- C. Le joindre à une version GitHub, téléchargé au démarrage : dépôt léger, mais une étape de plus, qui échoue sans Internet.
- À savoir : le modèle contient des morceaux de libellés du train (données synthétiques), pas les transactions. Il se relit avec la même version de scikit-learn, fixée dans `requirements.txt`.

**D-23, même sens**
- A. L'exiger (**retenu**) : corriger un achat ne change jamais un revenu. Opérations touchées à tort : 78 au lieu de 82 ; sans effet sur le rejeu, dont toutes les corrections sont des paiements.
- B. Ne rien ajouter : plus simple, mais un revenu peut disparaître du total des revenus.

**D-24, recherche du nom court dans le nom long**, au seuil de 0,85
- A. Lettre par lettre (**retenu**) : 98,33 % au rejeu, 78 opérations touchées à tort sur 167 739.
- B. Mots entiers seulement : 97,24 %, 26 touchées à tort. Retrouve moins bien un nom mal écrit suivi d'un quartier.
- Dans les deux cas, deux noms courts et proches restent confondus : « Taxi Ka » et « Taxi Kane ».

**D-30, trop d'alertes avec les plafonds proposés** (mesure : `tests/test_exports_bruts.py`, juin 2026, 10 utilisateurs)
- Constat : 67 alertes, dont 50 « dépassé », 17 « presque atteint » et aucun « risque ». Le loyer n'en explique que 9. La cause est la proposition elle-même : la prévision est une médiane (D-25), donc environ un mois sur deux la dépasse, souvent de beaucoup, et 10 % de marge n'y suffisent pas.
- A. Ne rien changer : règle simple, mais une alerte pour deux catégories sur trois finit par ne plus être lue.
- B. Montrer les 3 plus graves, les autres repliées derrière « Voir les autres » (**choisi par Saliou le 31/12**) : aucune n'est supprimée, ni D-27 ni D-28 ne changent. L'API les donne toutes.
- C. Porter la marge de 10 à 50 % : 44 alertes au lieu de 67, mais des plafonds trop larges pour aider à dépenser moins.
- D. Ne signaler un dépassement qu'au-delà de 5 000 F : 25 « dépassé » au lieu de 50, mais un plafond de 3 000 F dépassé du double resterait muet.
