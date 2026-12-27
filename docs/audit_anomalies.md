# Audit des anomalies

> Fichier généré par `python -m ml.audit` : ne pas le modifier à la main.
> Aucune donnée n'a été modifiée. Traitements validés par Saliou (`docs/decisions.md`, D-02 à D-10 et D-16) et appliqués par `python -m ml.nettoyage`.

Train : 423 495 lignes, dont 419 302 distinctes. Test : 64 465 lignes. Lignes du train touchées par au moins une anomalie : 48 597 (11,5 %).

## Anomalies trouvées, de la plus gênante à la moins gênante

| Anomalie | Fichier | Lignes | Exemple | Proposition (corriger, exclure, conserver) | Pourquoi |
|---|---|---|---|---|---|
| Montant 100 fois trop grand | transactions_train | 399 (395 hors copies ; test : sans objet) | T0002276 : libelle=« Frai tenue de compte », montant_fcfa=« 230000 », categorie=« FRAIS » | Corriger : diviser par 100 | Peu de lignes, mais elles faussent les totaux et la prévision (D-06) |
| Catégorie impossible pour le type d'opération | transactions_train | 3 348 (3 323 hors copies ; test : sans objet) | T0000187 : type_operation=« transfert_envoye », libelle=« Transfert à Fatou S. », categorie=« FRAIS » | Corriger si le type n'admet qu'une catégorie, sinon traiter comme manquante | Un salaire ne peut pas être un frais : l'étiquette est fausse (D-09) |
| Catégorie contraire à presque toutes les lignes de même libellé | transactions_train | 2 964 (2 950 hors copies ; test : sans objet) | T0000317 : libelle=« Achat Billet bus Parcelles », categorie=« FAMILLE » | Corriger : catégorie majoritaire du libellé | Même commerce, mauvaise étiquette : le modèle apprendrait une erreur (D-09) |
| Loyer chez un utilisateur hébergé | transactions_train | 190 (188 hors copies ; test : sans objet) | T0002726 : user_id=« U0338 », libelle=« Serigne Business », categorie=« LOGEM » | Traiter comme catégorie manquante | Un hébergé ne paie pas de loyer : l'étiquette est fausse (D-09) |
| Ligne copiée (toutes colonnes identiques) | transactions_train | 4 193 (0 hors copies ; test : 0) | T0000189 : date_heure=« 2024-07-01 11:18:16 », libelle=« tissu Cheikh D. », montant_fcfa=« 16600 » | Exclure la copie, garder l'original | Même identifiant : l'opération serait comptée deux fois (D-02) |
| Catégorie manquante | transactions_train | 8 459 (8 386 hors copies ; test : sans objet) | T0000002 : libelle=« Transfert a Ibrahima B. depense maison », montant_fcfa=« 59500 » | Exclure de l'entraînement, conserver pour la prévision | Rien à apprendre, mais la dépense a bien eu lieu (D-07) |
| Montant négatif | transactions_train | 1 696 (1 677 hors copies ; test : 0) | T0000007 : montant_fcfa=« -2900 », sens=« debit » | Corriger : valeur absolue | Le sens est déjà donné par la colonne `sens` (D-05) |
| Date au format JJ/MM/AAAA | transactions_train | 12 688 (12 579 hors copies ; test : 0) | T0000086 : date_heure=« 01/07/2024 09:14 » | Corriger : format unique | Date valide, seulement écrite autrement (D-04) |
| Écriture incohérente de `source` | transactions_train | 16 934 (16 772 hors copies ; test : 0) | T0000006 : source=« WAVE  » | Corriger : 4 valeurs officielles | « WAVE  », « OM », « banque » et « especes » sont sans ambiguïté (D-03) |
| Libellé manquant | transactions_train | 2 116 (2 096 hors copies ; test : 0) | T0000265 : type_operation=« paiement_marchand », categorie=« RESTO » | Exclure de l'entraînement, conserver pour la prévision | Pas de texte à apprendre, mais montant et catégorie restent utiles (D-08) |
| `categorie_initiale` différente de celle du train | corrections_utilisateurs | 98 | T0000539 : libelle=« AchatC hez Modou 3 », categorie_initiale=« TRANSP », categorie=« TELECOM » | Corriger le train avec `categorie_initiale` | La correction donne la vraie catégorie de départ (D-09) |
| Catégorie vide dans le train, connue par la correction | corrections_utilisateurs | 135 | T0014791 : libelle=« CB Staiton Grand-Yoff 4 », categorie_initiale=« TRANSP » | Corriger : reprendre `categorie_initiale` | Valeur certaine, rien à deviner (D-07) |
| Libellé vide dans le train, connu par la correction | corrections_utilisateurs | 27 | T0005046 : libelle=« CB Sow Services » | Corriger : reprendre le libellé | Valeur certaine, rien à deviner (D-08) |

« Hors copies » : ce qui reste une fois les copies exclues. Une ligne peut avoir plusieurs anomalies. « Sans objet » : le contrôle a besoin de la catégorie, absente du test.

## Ce qui appuie ces propositions

- **Facteur 100.** Sur 8 256 salaires virés, 8 252 sont égaux au revenu déclaré et 4 valent exactement 100 fois ce revenu. Les montants signalés pèsent 9,0 % des dépenses pour 0,09 % des lignes.
- **Étiquettes fausses.** 98 des 6 888 corrections étiquetées contredisent le train (1,4 %). Pour les types qui n'admettent qu'une catégorie, l'erreur est aussi de 1,4 % (1 725 sur 121 924). Les contrôles repèrent 4 208 lignes distinctes ; d'autres restent invisibles quand le libellé est ambigu. Fiabilité de la règle du libellé : 50 erreurs confirmées sur 50 lignes vérifiables par une correction.
- **Dates JJ/MM.** 7 303 dates ont un premier nombre supérieur à 12, 0 un second : le jour vient bien d'abord. Lues ainsi, les dates suivent l'ordre des identifiants (0 retour en arrière).

## Variantes de libellés : à normaliser, jamais à supprimer

| Variante | Train | Test |
|---|---|---|
| Tout en majuscules | 126 714 | 19 289 |
| Mot abrégé (« marc. ») | 17 879 | 2 696 |
| Mot rare, faute de frappe probable (estimation) | 26 903 | 4 172 |
| Espace en trop | 379 | 72 |
| Libellés distincts | 145 472 | 36 499 |
| Libellés distincts sans casse, accents ni grands numéros | 72 090 | 21 432 |

Aucune ligne du test ne sera supprimée : les prédictions sont obligatoires pour toutes.

## Contrôles sans anomalie

- Identifiant en double, contenu différent (transactions)
- Même contenu sous un autre identifiant (transactions)
- Écriture incohérente de `type_operation` (transactions)
- Écriture incohérente de `sens` (transactions)
- Code absent de `categories.csv` (transactions)
- Montant non numérique (transactions)
- Montant nul (transactions)
- Montant non entier (transactions)
- Date illisible (transactions)
- Date hors de juillet 2024 à juin 2026 (transactions)
- Opération antérieure à l'inscription (transactions)
- Sens contraire au type d'opération (transactions)
- `user_id` absent de `utilisateurs.csv` (transactions)
- `transaction_id` manquant (transactions)
- `user_id` manquant (transactions)
- `date_heure` manquant (transactions)
- `source` manquant (transactions)
- `type_operation` manquant (transactions)
- `montant_fcfa` manquant (transactions)
- `sens` manquant (transactions)
- Correction sans transaction, ou d'un autre utilisateur (corrections_utilisateurs)
- Correction antérieure à l'opération (corrections_utilisateurs)
- Transaction corrigée deux fois (corrections_utilisateurs)
- Correction qui ne change rien (corrections_utilisateurs)
- Utilisateur en double (utilisateurs)
- Champ manquant (utilisateurs)
- Âge hors de 18 à 100 ans (utilisateurs)
- Revenu non numérique, nul ou négatif (utilisateurs)
- Deux plafonds pour le même couple utilisateur, catégorie (budgets)
- Plafond non numérique, nul ou négatif (budgets)
- Catégorie qui n'est pas une dépense (budgets)
- Utilisateur inconnu (budgets)
