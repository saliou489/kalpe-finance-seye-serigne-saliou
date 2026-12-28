# C08 : la catégorisation dans l'application (EF5)

## Objectif
Chaque opération importée reçoit une catégorie et un score de confiance, visibles à l'écran. Un clone du dépôt sait classer sans les données.
Pas de correction par l'utilisateur (C09), pas de prévision, pas de tableau de bord.

## 1. Le modèle entre dans Git (D-18)
- Relancer `python -m ml.entrainer` et vérifier que `categories_test.csv` ne change pas : le modèle versionné est bien celui du fichier noté.
- Retirer `modeles/` de `.gitignore` ; `*.joblib` marqué binaire dans `.gitattributes` ; présent dans l'image Docker.
- Une seule fois : ne plus le réentraîner sans décision de Saliou.

## 2. Classer à l'import
- **Une seule fonction** décide de la catégorie, pour toutes les opérations d'un relevé à la fois. Aujourd'hui elle n'appelle que le modèle ; en C09, les corrections de l'utilisateur passeront avant. Prévoir la place, sans écrire C09.
- Origine enregistrée : « modèle ». Le score est celui du modèle, non retouché.
- Le modèle est chargé une seule fois par processus, pas à chaque import. Donner la mémoire occupée par le serveur.
- Les doublons ne modifient jamais une opération déjà classée.
- Modèle absent ou illisible : l'import marche quand même, les opérations restent « Non classée », et le terminal l'explique clairement.
- Une commande classe les opérations encore sans catégorie. Elle est lancée au démarrage, sans toucher aux autres.

## 3. À l'écran (D-19)
- Liste et détail : catégorie, score en pourcentage, et mention « à vérifier » sous 0,8. Le seuil est dans la configuration, pas dans les gabarits. La mention ne repose pas que sur la couleur.
- Une opération sans score (comptes de démonstration) n'affiche ni score ni mention.
- Liste : un filtre « à vérifier » avec leur nombre, conservé d'une page à l'autre.
- Bilan d'import : combien d'opérations classées, combien à vérifier.
- API : ajouter `a_verifier`.

## 4. Pannes visibles
Avec `DEBUG=0`, une erreur 500 s'écrit en entier dans le terminal, sans rien montrer de technique à l'utilisateur. Aucun mot de passe ni contenu de `.env` dans les journaux.

## 5. Contrôle
- Importer les 40 relevés : 1 915 opérations, toutes avec une catégorie et un score. Donner leur répartition par catégorie, la part « à vérifier », et 15 exemples tirés au hasard avec la graine. Signaler ce qui paraît étrange : ces opérations n'ont pas de réponse connue.
- **1 000 lignes importées, catégorisation comprise, en moins de 10 s** (exigence du cahier) : mesurer le premier import après un démarrage, chargement du modèle compris, et le suivant.
- Même réponse dans l'application et dans `ml/` pour les mêmes opérations.

## 6. Tests
Toute opération importée a une catégorie, un score entre 0 et 1 et l'origine « modèle » ; seuil « à vérifier » juste en dessous, égal et au-dessus de 0,8 ; filtre limité aux opérations de l'utilisateur ; import possible sans modèle ; doublon sans effet sur une opération classée ; durée ; erreur 500 écrite dans le journal.

## 7. Livrables
`docs/rapport.md` (5 lignes au maximum), `README.md`, planning du 29/12 coché.

## 8. Commits (après le OK de Saliou)
1. `C08: modèle entraîné versionné (D-18)`
2. `C08: catégorie et score de confiance dans l'application (EF5)`, avec cette consigne et `docs/decisions.md`

## 9. Compte rendu
Format du §11 de `CLAUDE.md`, en commençant par le parcours à l'écran avec les fichiers de U0601, puis la durée mesurée.
