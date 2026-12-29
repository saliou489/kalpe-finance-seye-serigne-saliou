# C09 : correction apprise (EF6) et `corrections_rejeu.csv`

## Objectif
L'utilisateur corrige une catégorie ; l'opération suivante chez ce commerce prend la sienne, **pour lui seulement**, sans réentraînement. La même fonction produit le fichier noté.
Pas de prévision ni de tableau de bord. Le modèle versionné n'est pas réentraîné.

## 1. Reconnaître un commerce (D-20)
- `ml/preferences.py`, sans Django : à partir d'un libellé et des corrections **antérieures** d'un utilisateur, rendre la catégorie à appliquer, ou rien.
- Nom du commerce : libellé normalisé sans la façon de payer. Ressemblance entre deux noms, et entre le plus court et chaque morceau de même longueur du plus long, car un quartier s'ajoute parfois (« Abonnement TV Niang Keur-Massar »). Même commerce à partir de 0,85, **seulement si les petits numéros sont les mêmes**.
- Plusieurs correspondances : la plus ressemblante ; à égalité, la plus récente.
- Un nom trop pauvre pour désigner un commerce ne se généralise pas. « Envoi 78*****34 » devient « envoi » une fois normalisé : corriger un envoi ne doit **jamais** changer tous les autres. Pour un numéro masqué, exiger le même numéro masqué.
- La bibliothèque standard suffit pour comparer (`difflib`). Mesurer la durée.

## 2. Rejeu (cahier §6.2)
`python -m ml.rejouer` écrit `predictions/corrections_rejeu.csv` (`transaction_id,categorie_proposee`, 7 023 lignes) :
- ordre de `date_correction` ; avant chaque ligne, seules les corrections antérieures du même utilisateur ; rien trouvé : `categorie_initiale` ;
- la première correction d'un couple (initiale, corrigée) d'un utilisateur ne compte pas : proposer `categorie_initiale`.
- **Interdit** : déduire la réponse de la seule catégorie initiale (D-20). Ce raccourci donne 100 % et ne vaut rien dans l'application ; l'expliquer dans le rapport.

Mesures : taux d'apprentissage sur les lignes comptées, taux avec comparaison exacte du nom, effet du seuil (0,75 à 1), et opérations touchées à tort : celles des mêmes utilisateurs, absentes du fichier des corrections, que la règle changerait. Repères du pilotage : 385 premières fois, 6 638 lignes comptées, 98,1 % à 0,85, 90,4 % en comparaison exacte, 54 touchées à tort sur 167 739 (avec une condition en plus : même catégorie de départ). Expliquer un écart, ne pas l'ajuster. Montrer 10 erreurs restantes.

## 3. Dans l'application
- Page de détail et liste : changer la catégorie d'une opération. Toutes les catégories sont proposées.
- Enregistrer la correction (catégories initiale et corrigée, date), passer l'opération à l'origine « correction », retirer le score et la mention « à vérifier ».
- `classer()` : les corrections de l'utilisateur d'abord, puis le modèle. Origine « correction », sans score.
- **D-21** : après une correction, dire combien d'opérations déjà importées de ce commerce ont une autre catégorie, les montrer, et proposer de les changer. Jamais sans accord. Une opération corrigée à la main n'est pas changée par cette proposition.
- Corriger de nouveau remplace la préférence : la plus récente gagne. Confirmer la catégorie proposée enlève aussi « à vérifier », et compte comme une préférence.
- Page « Mes corrections » : ce que l'application a retenu, avec la possibilité d'oublier une préférence.
- Cloisonnement (RV01 n° 6) : la transaction corrigée se cherche par `.pour(request.user)` ; A ne peut ni corriger une opération de B, ni profiter de ses corrections.
- Import de 1 000 lignes avec 100 corrections enregistrées : toujours moins de 10 s.

## 4. Tests
Correction puis nouvel import : la catégorie corrigée est prise, variantes de casse, d'accents, d'abréviation et de faute comprises ; même commerce chez un autre utilisateur : inchangé ; « Kane » et « Kane 3 » distincts ; un envoi corrigé ne change pas les autres ; dernière correction gagnante ; aucune modification du passé sans accord ; opération de B : 404 ; préférence oubliée ; format de `corrections_rejeu.csv` ; **le rejeu n'utilise jamais une correction postérieure** (vérifier en modifiant le futur : le passé ne change pas).

## 5. Livrables
`docs/rapport.md` : section « Correction apprise », 10 lignes au maximum ; `README.md` ; ne pas cocher le 30/12.

## 6. Commits (après le OK de Saliou)
1. `C09: reconnaissance du commerce et rejeu des corrections`, avec cette consigne et `docs/decisions.md`
2. `C09: correction apprise dans l'application (EF6)`

## 7. Compte rendu
Format du §11 de `CLAUDE.md`, en commençant par le taux au rejeu, puis le parcours exact à montrer au jury pour EF6 avec les fichiers de U0601 (quel commerce corriger dans le premier fichier, où voir l'effet dans le second).
