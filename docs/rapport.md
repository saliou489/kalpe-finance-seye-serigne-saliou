# Rapport Kalpé Finance

## Audit des anomalies

L'audit (`python -m ml.audit`) applique une fonction testée par contrôle ; le détail chiffré est dans `docs/audit_anomalies.md`. Au moins une anomalie touche 48 826 des 423 495 lignes du train (11,5 %).

- **Les plus gênantes** : 399 montants 100 fois trop grands, soit 9,0 % des dépenses pour 0,09 % des lignes ; au moins 4 442 étiquettes suspectes ; 4 193 lignes copiées.
- **Incomplètes** : 8 459 catégories et 2 116 libellés manquants.
- **De forme** : 16 934 écritures de `source`, 12 688 dates JJ/MM/AAAA, 1 696 montants négatifs.
- Les étiquettes fausses ne sautent pas aux yeux. Les corrections des utilisateurs et les types à catégorie unique donnent le même taux d'erreur : 1,4 %.
- Le test ne présente aucune des anomalies vérifiables sans catégorie, seulement des variantes de libellés : aucune de ses lignes n'est retirée.
- Traitement proposé : corriger ce qui est certain, n'exclure que les copies, écarter du seul entraînement les lignes sans catégorie ou sans libellé (`docs/decisions.md`, D-02 à D-10).
