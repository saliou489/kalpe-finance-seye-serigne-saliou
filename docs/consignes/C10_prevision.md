# C10 : prévision du budget (EF7) et `budget_juillet_2026.csv`

## Objectif
Prévoir juillet 2026 pour les 520 utilisateurs et les 12 catégories de dépense, comparer honnêtement plusieurs méthodes, et afficher la prévision dans l'application.
Pas de plafonds, d'alertes ni de tableau de bord (C11). Ni le modèle de catégorisation ni les deux CSV déjà notés ne changent.

## 1. Table des dépenses mensuelles
- `ml/prevision.py` : utilisateur x catégorie x mois (520 x 12 x 24), zéros compris. Dépense = débit et catégorie de type `depense`.
- D-07 : les lignes sans catégorie, avec un libellé, sont classées par le modèle, puis la règle des montants 100 fois trop grands (D-06) est repassée sur elles. Celles sans libellé restent à part : dire combien et quel montant.
- La référence est `categorie`, pas `categorie_corrigee`.

## 2. Méthodes à comparer
Moyenne des 3 derniers mois, moyenne de 12 mois, médiane de tout l'historique, et **méthode retenue (D-25)** : diviser chaque mois passé par son effet (total de la catégorie ce mois-là, rapporté à son mois médian), prendre la médiane, multiplier par l'effet du même mois les années précédentes.
- **Trois mois passés : avril, mai et juin 2026** (exigence du cahier). Ajouter le détail sur 12 mois pour montrer la stabilité.
- **Jamais le futur** : pour prévoir un mois, ni ses données ni les suivantes, y compris dans les effets de mois. Un test modifie le futur et vérifie que la prévision ne bouge pas.
- Repères du pilotage, sans les lignes reclassées par le modèle : 0,637 ; médiane 0,535 ; retenue 0,527. Expliquer un écart, ne pas l'ajuster.
- **Fêtes** (cahier) : WAPE des mois de fête face aux autres, et l'essai du Magal de D-12.
- **Montants aberrants** (cahier) : refaire la mesure en remettant les montants 100 fois trop grands, pour la moyenne et pour la médiane.
- WAPE par catégorie : dire lesquelles sont presque imprévisibles et pourquoi.

## 3. Fichier noté
`python -m ml.prevoir` écrit `predictions/budget_juillet_2026.csv` (`user_id,categorie,montant_prevu`, 6 240 lignes, ordre du modèle de soumission). Montants entiers, positifs ou nuls, jamais vides. Test de format comme pour les deux autres. Comparer le total prévu à celui de juillet 2025 et expliquer l'écart.

## 4. Dans l'application
- Les effets de mois tiennent dans un petit fichier versionné de `modeles/` (12 catégories x 12 mois, aucune donnée personnelle) : un utilisateur n'a presque jamais un an d'historique.
- **La même fonction** que pour le fichier noté, appliquée à l'historique de l'utilisateur.
- Mois prévu : celui qui suit sa dernière opération, pas la date du jour (les relevés de démonstration s'arrêtent en juin 2026). Un mois sans opération au milieu compte comme zéro ; rien avant la première opération.
- Moins de 3 mois d'historique : pas de prévision, un message dit combien il en manque.
- **D-26** : total prévu à part (médiane des totaux mensuels, avec l'effet du mois), et « Imprévus » = total moins somme des catégories, jamais négatif : si la somme dépasse, elle devient le total.
- Page « Prévision » : montant par catégorie et total, à côté de la dépense du dernier mois ; explication en deux phrases simples ; **limites écrites sur la page** (dépenses rares, fêtes, historique court, relevés non importés). Mois écrits en français. `/api/previsions/` donne la même chose.
- Les catégories corrigées par l'utilisateur sont prises en compte tout de suite. Cloisonnement comme ailleurs.

## 5. Tests
Médiane et effet de mois sur un petit cas calculé à la main ; pas de futur ; dépense rare prévue à 0 mais comptée dans les imprévus ; épargne, retraits et revenus exclus ; moins de 3 mois ; mois vide ; passage de décembre à janvier ; données de B absentes ; format du CSV.

## 6. Livrables
- `docs/evaluation_prevision.md` **généré par le script** ; `notebooks/03_prevision.ipynb` court, avec 2 graphiques.
- `docs/rapport.md` : section « Prévision », 12 lignes au maximum ; `README.md` ; planning du 30/12 coché.

## 7. Commits (après le OK de Saliou)
1. `C10: comparaison des méthodes et budget_juillet_2026.csv`, avec cette consigne et `docs/decisions.md`
2. `C10: prévision dans l'application (EF7)`

## 8. Compte rendu
Format du §11 de `CLAUDE.md`, en commençant par le tableau des méthodes sur les trois mois, puis la prévision affichée pour U0601 (catégories, imprévus, total) et ce qui y paraît étrange.
