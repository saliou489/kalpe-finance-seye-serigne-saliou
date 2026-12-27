# Rapport Kalpé Finance

## Audit des anomalies

L'audit (`python -m ml.audit`) applique une fonction testée par contrôle ; le détail chiffré est dans `docs/audit_anomalies.md`. Au moins une anomalie touche 48 572 des 423 495 lignes du train (11,5 %).

- **Les plus gênantes** : 399 montants 100 fois trop grands, soit 9,0 % des dépenses pour 0,09 % des lignes ; au moins 4 173 étiquettes suspectes ; 4 193 lignes copiées.
- **Incomplètes** : 8 459 catégories et 2 116 libellés manquants.
- **De forme** : 16 934 écritures de `source`, 12 688 dates JJ/MM/AAAA, 1 696 montants négatifs.
- Les étiquettes fausses ne sautent pas aux yeux. Les corrections des utilisateurs et les types à catégorie unique donnent le même taux d'erreur : 1,4 %.
- Le test ne présente aucune des anomalies vérifiables sans catégorie, seulement des variantes de libellés : aucune de ses lignes n'est retirée.
- Traitement validé : corriger ce qui est certain, n'exclure que les copies, écarter du seul entraînement les lignes sans catégorie ou sans libellé (`docs/decisions.md`, D-02 à D-10).

## Nettoyage

`python -m ml.nettoyage` applique les décisions D-02 à D-10, une fonction testée par règle ; le détail est dans `docs/nettoyage.md`. L'ordre compte : la catégorie est corrigée avant le montant, car une erreur de facteur 100 se juge par rapport à la catégorie. Les valeurs d'origine et la règle appliquée restent dans le fichier. Une catégorie fausse dont la bonne valeur reste inconnue est vidée, et la dépense est conservée pour la prévision.

| | Lignes | Catégories impossibles | Sans catégorie | Sans libellé | Montants x 100 | Utilisables pour apprendre |
|---|---|---|---|---|---|---|
| Avant | 423 495 | 3 348 | 8 459 | 2 116 | 399 | 412 958 (copies et erreurs comprises) |
| Après | 419 302 | 0 | 6 715 | 2 069 | 0 | 410 548 |

Limite : 20 lignes sans catégorie gardent un montant suspect, à revoir quand le modèle les aura classées.
