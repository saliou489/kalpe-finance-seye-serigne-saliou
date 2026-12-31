# C11 : tableau de bord, plafonds et alertes (EF8)

## Objectif
La page qu'on montre en premier : où part l'argent, ce qui dépasse, ce qui va dépasser. C'est la dernière exigence.
Ni les modèles, ni les 3 CSV notés ne changent. Pas de nouvelle méthode de prévision.

## 1. Plafonds (D-28)
- Page « Mes plafonds » : les 12 catégories de dépense, un montant facultatif chacune, enregistrées en une fois. Vide = pas de plafond.
- Montant proposé : la prévision de la catégorie plus 10 %, arrondie aux 500 F supérieurs ; rien si la prévision est à 0 ou absente. La proposition est **visible mais pas enregistrée** tant que l'utilisateur ne l'accepte pas ; un bouton les reprend toutes.
- Montant nul, négatif ou illisible : message sur la bonne ligne, le reste de la saisie est gardé.

## 2. Tableau de bord (D-29), nouvelle page d'accueil
- **Mois de référence** : le dernier mois qui contient une opération, pas la date du jour (les relevés de démonstration s'arrêtent en juin 2026). L'écrire en clair.
- **Filtre** : ce mois, 3 mois, 6 mois, dates au choix. Les dates sont vérifiées (ordre, format) ; le filtre est dans l'adresse, pour rester au rechargement. La période affichée est écrite en toutes lettres.
- Total des dépenses, et écart avec la période précédente de même durée. Sans données avant, le dire au lieu d'afficher « +100 % ».
- Revenus de la période, à part. L'épargne et les retraits ne sont pas des dépenses : les montrer à part ou l'écrire.
- Dépenses par catégorie, de la plus forte à la plus faible, avec montant, part du total, et barre face au plafond. Un clic mène aux transactions de cette catégorie et de cette période.
- Évolution mois par mois, avec le montant lisible sans survoler.
- Rappels : opérations « à vérifier », « Non classée », et lien vers la prévision.
- Compte vide : une page d'accueil qui invite à importer un premier relevé.

## 3. Alertes (D-27)
- « Dépassé » : dépense du mois strictement au-dessus du plafond, avec le montant du dépassement.
- « Presque atteint » : de 80 % à 100 % compris, seulement pour le mois de référence.
- « Risque le mois prochain » : prévision au-dessus du plafond, avec les deux montants.
- Un plafond est mensuel : si la période couvre plusieurs mois, les alertes portent sur son dernier mois, et c'est écrit. Le risque du mois prochain ne s'affiche que si ce mois est le mois de référence.
- Une seule ligne par catégorie : la plus grave d'abord, le risque ajouté à la suite. Les alertes sont en haut de page, avec un mot et pas seulement une couleur.
- Seuil de 80 % dans la configuration. Une seule fonction calcule les alertes, utilisée par la page et par `/api/tableau-de-bord/`.
- Mesurer : avec les plafonds proposés, combien d'alertes chacun des 10 utilisateurs de démonstration voit-il ? S'il y en a trop pour être utiles (par exemple un loyer fixe toujours « presque atteint »), proposer une règle dans `docs/decisions.md`, sans la choisir.

## 4. Présentation
- Graphiques en SVG ou CSS produits par le serveur : **aucun CDN**, aucune bibliothèque externe sans nécessité. Montants écrits en toutes lettres à côté des barres, contraste suffisant, page lisible sur téléphone.
- Garder le style actuel, sobre. Soigner cette page : c'est la première impression du jury. La regarder vraiment, sur ordinateur et sur mobile, avec U0601 et avec un compte vide.

## 5. Compte de démonstration
Le professeur se connecte d'abord avec `awa` : 6 opérations ne montrent rien. Lui donner **six mois d'opérations inventées** (janvier à juin 2026, environ 25 par mois, trois sources, libellés réalistes), toujours les mêmes à chaque installation, classées par la voie normale (modèle et scores), avec des plafonds qui déclenchent au moins une alerte de chaque sorte. `moussa` garde peu d'opérations et sert au cloisonnement. Ne rien copier des fichiers fournis. Une base déjà créée n'est pas modifiée : écrire dans le README qu'il faut `docker compose down -v` pour repartir à neuf.

## 6. Tests
Totaux calculés à la main ; filtre et dates fausses ; période précédente vide ; alertes à 79, 80, 100 et 101 % ; risque du mois prochain ; épargne, retraits et revenus hors dépenses ; correction d'une catégorie qui change le tableau aussitôt ; plafonds et tableau de B invisibles pour A ; compte vide ; création de la démonstration deux fois sans doublon ; page en moins de 2 s avec 5 000 opérations.

## 7. Livrables
`docs/rapport.md` : section « Tableau de bord et alertes », 8 lignes au maximum ; `README.md` (comptes de démonstration, parcours) ; `docs/schema.md` si besoin. Ne pas cocher le 31/12 : la relecture 2 vient après.

## 8. Commits (après le OK de Saliou)
1. `C11: plafonds et alertes`, avec cette consigne et `docs/decisions.md`
2. `C11: tableau de bord et compte de démonstration (EF8)`

## 9. Compte rendu
Format du §11 de `CLAUDE.md`, en commençant par ce que Saliou doit voir à l'écran avec `awa`, puis le nombre d'alertes par utilisateur de démonstration.
