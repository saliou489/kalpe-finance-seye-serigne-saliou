# Décisions du projet

| N° | Date | Décision | Pourquoi | Statut |
|---|---|---|---|---|
| D-01 | 25/12/2026 | Django 5.2 LTS, gabarits Django et quelques adresses JSON `/api` | Comptes et protections fournis par Django ; la 6.x exige Python 3.12 ; le cahier parle d'une « application web et API » | validée |
| D-02 | 26/12/2026 | Copies de lignes : **exclure la copie**, garder l'original | Toutes les colonnes sont identiques, identifiant compris ; l'opération serait comptée deux fois | proposée |
| D-03 | 26/12/2026 | `source` : **corriger** vers Wave, Orange Money, Banque ou Espèces | « WAVE  », « OM », « banque », « especes » n'ont qu'un sens possible | proposée |
| D-04 | 26/12/2026 | Dates JJ/MM/AAAA : **corriger** vers le format unique, jour en premier | Date valide ; l'ordre des identifiants confirme la lecture. Seules les secondes sont perdues | proposée |
| D-05 | 26/12/2026 | Montants négatifs : **corriger** par la valeur absolue | Le sens est déjà dans la colonne `sens`, toujours cohérente avec le type | proposée |
| D-06 | 26/12/2026 | Montants 100 fois trop grands : **corriger** en divisant par 100, au-delà de 20 fois la médiane de l'utilisateur (options ci-dessous) | Des salaires valent exactement 100 fois le revenu déclaré | proposée |
| D-07 | 26/12/2026 | Catégorie manquante : **exclure de l'entraînement, conserver pour la prévision** (options ci-dessous) | On n'apprend pas sans réponse, mais la dépense existe | proposée |
| D-08 | 26/12/2026 | Libellé manquant : **exclure de l'entraînement, conserver pour la prévision** ; reprendre le libellé quand une correction le donne | Le montant et la catégorie restent bons ; le test n'a aucun libellé vide | proposée |
| D-09 | 26/12/2026 | Étiquettes fausses : **corriger** quand la bonne catégorie est connue, sinon traiter comme manquante (options ci-dessous) | Environ 1,4 % des étiquettes sont fausses, mesuré de deux façons | proposée |
| D-10 | 26/12/2026 | Variantes de libellés : **conserver** toutes les lignes ; retirer casse, accents, chiffres et espaces en trop pour comparer (options ci-dessous) | Le test contient les mêmes variantes : le modèle doit les supporter | proposée |

## Options pour les vrais choix

**D-06, montants 100 fois trop grands**
- A. Diviser par 100 (**recommandé**) : garde l'opération avec un montant plausible.
- B. Exclure : simple, mais une dépense réelle disparaît, par exemple un loyer.
- C. Conserver : fausse les totaux et la prévision.
- Seuil : entre 15 et 30 fois la médiane, le nombre de lignes trouvées change peu, d'où 20. Limite : une petite dépense multipliée par 100 peut passer sous le seuil. La règle s'applique après D-07 et D-09, car elle a besoin de la catégorie.

**D-07, catégorie manquante**
- A. Reprendre la valeur donnée par une correction, exclure les autres de l'entraînement, puis les faire classer par le modèle pour la prévision (**recommandé**).
- B. Exclure partout : simple, mais la prévision sous-estime les dépenses.
- C. Deviner avant l'entraînement : le modèle apprendrait ses propres suppositions.

**D-09, étiquettes fausses**
- A. Corriger, dans cet ordre : `categorie_initiale` d'une correction, catégorie unique du type, catégorie majoritaire du libellé. Les autres incohérences deviennent des catégories manquantes (**recommandé**).
- B. Exclure toutes les lignes suspectes : simple, mais la prévision perd des dépenses.
- C. Conserver : le modèle supporte un peu de bruit, mais des salaires restent comptés en dépenses.
- Précaution : en validation, la catégorie majoritaire se calcule sur les seuls utilisateurs d'entraînement, sinon le score serait flatté.

**D-10, variantes de libellés**
- A. Normaliser, puis laisser le modèle comparer des morceaux de mots, ce qui absorbe fautes et abréviations (**recommandé**, à mesurer le 29/12).
- B. Corriger chaque faute avec un dictionnaire : plus long, et risque de confondre deux commerces.
