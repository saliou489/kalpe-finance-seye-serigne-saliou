# C05 : import des relevés (EF3, EF4)

## Objectif
Importer les trois formats sans retouche, sans doublon, en listant chaque ligne rejetée avec son motif.
Pas de modèle : les opérations importées restent « Non classée » jusqu'à C06. Pas de tableau de bord.

## 1. Lecteurs
Un lecteur par format, sans accès à la base : un fichier en entrée ; en sortie, les opérations valides et les lignes rejetées (numéro de ligne du fichier, contenu, motif). Ils se testent donc sans Django.

| Format | Particularités |
|---|---|
| Wave | virgule, UTF-8, date ISO en `Z`, montant signé (le signe donne le sens), devise XOF attendue |
| Orange Money | point-virgule, cp1252, JJ/MM/AAAA HH:MM, « 5 000 FCFA », sens et type d'opération fournis |
| Banque | point-virgule, UTF-8 avec BOM, 3 lignes d'en-tête, JJ/MM/AAAA, débit et crédit séparés, « 22 500,00 » |

- **Reconnaître le format par le contenu** (en-tête et encodage), jamais par le nom du fichier. L'utilisateur ne choisit rien.
- Une seule fonction pour lire un montant : espace normal, insécable ou fin ; des centimes différents de 00 font rejeter la ligne, on n'arrondit pas en silence.
- Une mauvaise ligne est rejetée, **le reste du fichier est importé**. Motifs courts et compréhensibles : « Date illisible », « Montant illisible », « Montant nul », « Libellé vide », « Débit et crédit remplis », « Nombre de colonnes incorrect »...
- Fichier vide, format inconnu, trop gros (limite dans les réglages) ou binaire : message clair, rien n'est enregistré, jamais d'erreur 500.

## 2. Doublons (D-13)
- Wave et Orange Money : l'identifiant du relevé.
- Banque : date, libellé, montant, sens et **rang** parmi les lignes identiques du même fichier.
- La clé de la banque utilise le libellé tel qu'écrit (espaces des bords retirés), pas le libellé normalisé : celui-ci retire les chiffres et confondrait deux numéros.
- Doublon dans la base ou répété dans le fichier : compté comme doublon, pas comme rejet.
- Import dans une transaction de base : tout ou rien. La contrainte d'unicité reste le dernier rempart si deux imports arrivent en même temps, sans erreur pour l'utilisateur.
- Écriture par lots : pas une requête par ligne.

## 3. Pages
- « Importer un relevé » : envoi d'un ou **plusieurs fichiers à la fois**, un bilan par fichier (format reconnu, ajoutées, doublons, rejetées).
- « Mes imports » : historique, et détail d'un import avec ses lignes rejetées et leur motif.
- Tout passe par `.pour(request.user)`. L'import de B demandé par A : 404.

## 4. Chiffres de contrôle
Relevés des 10 utilisateurs de `exports_bruts/`, comptés à part par la session de pilotage. En cas d'écart, chercher la cause, ne pas ajuster.

| Format | Lignes lues | Doublons | Opérations |
|---|---|---|---|
| Wave (2 fichiers par personne) | 1 220 | 172, tous en mars | 1 048 |
| Orange Money | 631 | 0 | 631 |
| Banque | 236 | 0 | 236 |
| Total | 2 087 | 172 | 1 915 |

Aucune ligne rejetée. Réimporter les 40 fichiers : 0 ajoutée, 2 087 doublons.

## 5. Tests
- Petits fichiers **inventés** dans `tests/donnees/`, versionnés, qui imitent chaque format, avec un mois commun aux deux fichiers Wave et un relevé contenant une ligne fausse par motif. Vérifier que `.gitignore` ne les bloque pas.
- Les trois imports ; mars compté une seule fois, dans les deux ordres d'import ; même fichier envoyé deux fois ; deux lignes bancaires identiques gardées, puis non doublées au second import ; même fichier importé par A et par B : chacun a ses lignes ; rejets et motifs ; format inconnu ; import de B en 404 ; accents d'Orange Money corrects.
- Durée : 1 000 lignes importées en moins de 10 s (le classement s'y ajoutera, viser beaucoup moins).
- Les 40 vrais fichiers : contrôle à lancer à la main sur le PC, sauté si `data/` est absent. `data/` ne doit entrer ni dans l'image ni dans Git.

## 6. Livrables
- `docs/fichiers_exemple/` : un relevé inventé contenant des erreurs, pour montrer les rejets en soutenance. S'il convient, c'est le même que celui des tests : ne pas le dupliquer.
- `docs/rapport.md` : section « Import des relevés », 8 lignes au maximum, avec la limite de D-13.
- `README.md` : comment essayer l'import, déclaration d'IA.
- Ne pas cocher le 28/12 ni poser `v0.1` : la relecture 1 vient d'abord.

## 7. Commits (après le OK de Saliou)
1. `C05: lecteurs des trois formats de relevé`, avec cette consigne et `docs/decisions.md`
2. `C05: import sans doublon et lignes rejetées`

## 8. Compte rendu
Format du §11 de `CLAUDE.md`, en commençant par le tableau des chiffres obtenus face aux chiffres de contrôle, puis le parcours exact à suivre à l'écran avec les fichiers de U0601.
