# C13 : nouveau design et 4 ajouts

## Objectif
Donner à toutes les pages le design de la maquette validée par Saliou le 31/12, lisible sur téléphone, tablette et ordinateur, avec un mode nuit, et ajouter 4 petites fonctions.
Ne changent pas : les règles de calcul, les modèles, la base (aucune migration), les réponses JSON existantes, les 3 CSV notés.

**Référence visuelle :** `notes/maquette_c13.html` (hors Git, à ouvrir dans un navigateur). On en reprend l'aspect et les couleurs, pas le code : la page y est fabriquée en JavaScript, ici elle reste en gabarits Django. Ses chiffres et ses opérations sont des exemples.

## 1. Règles communes
- Une seule feuille de style, `app/static/style.css`, et un seul petit script, `app/static/app.js` (menu, mode nuit). Rien depuis Internet, aucune nouvelle bibliothèque. Les icônes sont des SVG écrits dans un gabarit.
- Couleurs en variables CSS : thème clair « Vivante » par défaut, thème « Nuit » par un attribut sur `<html>`.
- Une couleur et une icône par catégorie, pour les **15** catégories, définies à un seul endroit. L'icône est décorative : le nom reste toujours écrit.
- Largeurs : une colonne sur téléphone, deux sur tablette (dès 640 px environ), la grille complète sur ordinateur. Aucun défilement de côté à 360, 390, 820 et 1280 px.
- Tout ce qui se touche fait au moins 44 px de haut (la maquette a quelques boutons à 40 px : les agrandir). Champs en 16 px au moins, sinon l'iPhone zoome.
- Un bouton réagit dès l'appui (`:active`, léger rétrécissement). Respecter `prefers-reduced-motion`.
- Contraste d'au moins 4,5 pour le texte, dans les deux thèmes. Une information n'est jamais portée par la couleur seule.
- Contour de focus visible, `aria-current="page"` sur la page active.

## 2. En-tête
- **Ordinateur** (dès 1200 px environ) : une seule ligne, avec la marque, le menu (Tableau de bord, Transactions, Plafonds, Prévision, Corrections, Imports), puis à droite le bouton « Importer un relevé », le nom, « Se déconnecter » et la lune.
- **En dessous** : marque, lune et bouton menu sur une ligne. Le menu déroulant part du bouton et contient les pages, l'import, le nom et la déconnexion. Il se ferme avec Échap (le focus revient au bouton), en touchant à côté ou en choisissant une page. `aria-expanded` suit son état.
- Sans JavaScript, le menu reste affiché et toute l'application fonctionne.
- La déconnexion reste un formulaire POST. Visiteur non connecté : Connexion, Inscription et la lune.
- **Mode nuit** : choix gardé dans le navigateur, appliqué avant l'affichage pour éviter un éclair blanc. Si le stockage est refusé, le bouton marche quand même pour la page.

## 3. Pages
| Page | À faire |
|---|---|
| Tableau de bord | Comme la maquette. Garder tout ce qui existe : dates au choix, message d'erreur de période, comparaison, mois des alertes, 3 alertes visibles et les autres repliées (D-30), « À vérifier », « Non classée », liens vers les transactions filtrées, compte vide |
| Transactions | Une fiche par opération, regroupées par jour. Le choix de catégorie et la validation restent possibles sans quitter la liste |
| Imports, résultat d'import, lignes rejetées, opérations du même commerce, corrections | Fiches sur téléphone, tableau dès que la largeur suffit |
| Prévision | Barres « dépensé » et « prévu » par catégorie, chiffres écrits, total, Imprévus et limites conservés |
| Plafonds | « Il vous reste X F » ce mois-ci ; propositions et erreurs conservées |
| Import | Zone claire pour choisir les fichiers, avec leurs noms affichés une fois choisis |
| Détail, connexion, inscription, pages d'erreur | Même style |

Messages : succès, information et erreur se distinguent par une icône et un mot, pas seulement par la couleur.

## 4. Les 4 ajouts
1. **« Il vous reste X F »** pour chaque catégorie avec plafond, sur le mois des alertes ; « Dépassé de X F » au-delà. Calcul fait côté serveur, à un seul endroit.
2. **Chercher un commerce** dans Transactions (`?q=`), sans tenir compte des majuscules ni des accents. La recherche s'ajoute aux filtres en cours et reste quand on change de page. Aucun résultat : le dire.
3. **Graphique des mois** en colonnes, avec Korité, Tabaski et Magal écrits sur le mois où ils pèsent : reprendre la règle de `mois_de_preparation`, sans la recopier. `data/` n'existe pas dans un clone : mettre les dates dans `ml/config.py`, et vérifier par un test qu'elles égalent le calendrier fourni quand il est présent. Le mois prévu est hachuré et marqué « Prévu », seulement s'il existe une prévision et qu'il suit le dernier mois affiché. Lisible jusqu'au nombre maximal de mois.
4. **Exporter en CSV** les opérations affichées, filtres et recherche compris : séparateur `;`, UTF-8 avec BOM pour Excel, cellules commençant par `=`, `+`, `-` ou `@` neutralisées dans les textes.

Et une sécurité : après « Oublier », le message propose **« Annuler »** (POST). L'annulation est refusée proprement si une correction plus récente du même commerce existe.

**Si le temps manque**, abandonner dans cet ordre : export CSV, « Annuler », barres de la prévision. Le dire dans le compte rendu. Jamais l'inverse : le design passe avant.

## 5. Tests
- Recherche, export et « Annuler » : résultat attendu, et **cloisonnement** (awa ne voit ni ne change rien de moussa).
- « Il vous reste » : sous le plafond, au plafond exact, au-delà.
- Graphique : fête sur le bon mois, mois prévu présent ou absent.
- Chaque page répond, connecté ou non, et n'appelle aucune adresse extérieure.
- Un test qui vérifie une balise précise peut suivre la nouvelle balise, mais il garde les mêmes valeurs. Donner la liste de ces tests dans le compte rendu.
- Regarder vraiment les pages à 390, 820 et 1280 px, dans les deux thèmes, avec un navigateur. Si c'est impossible, le dire.

## 6. Déroulé
1. Design de toutes les pages, tests, compte rendu court. Après le OK de Saliou : commit `C13: nouveau design et mode nuit`, push.
2. Ajouts, tests, compte rendu. Après son OK : commit `C13: recherche, export et repères du tableau de bord`, avec cette consigne, push.

Mettre à jour le README (étapes de démonstration, si un nom de bouton change) et le paragraphe Application du rapport. Une ligne dans `docs/decisions.md` : D-31, nouveau design et ajouts, choisis par Saliou le 31/12.

## 7. Compte rendu
Format du §11 de `CLAUDE.md`, court, en commençant par ce que Saliou doit ouvrir et regarder.
