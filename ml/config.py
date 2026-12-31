"""Constantes du projet : chemins, graine et seuils, réunis ici pour n'exister qu'à un seul endroit."""

from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DONNEES = RACINE / "data" / "kalpe_datasets"
DONNEES_PROPRES = RACINE / "data" / "propre"
DOCS = RACINE / "docs"

# Même graine partout, pour que les résultats soient reproductibles
GRAINE = 42

# Période annoncée par le README des données
DATE_DEBUT = "2024-07-01"
DATE_FIN = "2026-06-30"

# Un montant est extrême au-delà de 20 fois la médiane de l'utilisateur
SEUIL_EXTREME = 20

# Un libellé désigne une seule catégorie s'il est fréquent et presque toujours classé pareil
LIBELLE_MIN_LIGNES = 20
LIBELLE_MIN_PART = 0.95

# Libellés gardés en mémoire (environ 44 Mo). Le train et le test en ont 163 702 différents :
# un cache plus petit que cela se viderait avant de resservir
LIBELLES_EN_CACHE = 200_000

# Un mot vu moins de 50 fois dans le train est sans doute mal orthographié
MOT_RARE_MAX = 50

# Exploration : graphiques et fêtes étudiées (noms du calendrier fourni)
FIGURES = DOCS / "figures"
FETES = ["Korité", "Tabaski", "Magal de Touba"]
# Leurs dates, pour le graphique de l'application : data/ n'existe pas dans un clone. Un test les compare au calendrier fourni
DATES_FETES = {
    "2024-08-23": "Magal de Touba",
    "2025-03-31": "Korité",
    "2025-06-07": "Tabaski",
    "2025-08-13": "Magal de Touba",
    "2026-03-20": "Korité",
    "2026-05-27": "Tabaski",
    "2026-08-02": "Magal de Touba",
}

# Une fête qui tombe dans les 10 premiers jours se prépare surtout le mois d'avant
FETE_DEBUT_DE_MOIS = 10

# Modèle de catégorisation (D-17)
MODELE = RACINE / "modeles" / "categorisation.joblib"
PREDICTIONS = RACINE / "predictions"
VALIDATION = DONNEES_PROPRES / "validation_croisee.csv"  # prédictions de la validation croisée
SCORE_A_VERIFIER = 0.8  # en dessous, le modèle hésite et son score est trop optimiste (D-19)
GROUPES = 5  # groupes d'utilisateurs de la validation croisée
COMMERCE_MIN_LIGNES = 10  # en dessous, un « nouveau commerce » est surtout un nom mal écrit
ALPHA = 1e-6  # frein au par cœur : plus il est grand, plus le modèle reste simple
PASSAGES = 12  # nombre de lectures du train
POIDS_HORS_TEXTE = 0.5  # le montant et le sens aident, mais le libellé décide
TRANCHES_PAR_DOUBLEMENT = 2  # deux tranches de montant entre 1 000 et 2 000 FCFA
MIN_LIBELLES = 2  # un morceau vu une seule fois n'apprend rien d'utile sur un autre utilisateur

# Correction apprise (D-20)
SEUIL_COMMERCE = 0.85  # ressemblance à partir de laquelle deux noms désignent le même commerce
SEUILS_ESSAYES = [0.75, 0.80, 0.85, 0.90, 0.95, 1.0]  # comparés par ml/rejouer.py
COMPARAISONS_EN_CACHE = 50_000  # les mêmes noms reviennent souvent ; la limite protège la mémoire du serveur

# Prévision (D-25, D-26)
EFFETS_MOIS = RACINE / "modeles" / "effets_mois.csv"  # lu par l'application, sans aucune donnée personnelle
MOIS_COMPARES = 3  # avril, mai et juin 2026 : la comparaison exigée par le cahier
MOIS_DETAILLES = 12  # la même mesure sur un an, pour voir si le résultat est stable
MOIS_MINIMUM = 3  # en dessous, l'application ne prévoit rien : une médiane de 1 ou 2 mois ne veut rien dire
HISTORIQUES_ESSAYES = [3, 6, 12]  # en mois : un nouvel utilisateur n'a presque jamais un an de relevés

# Plafonds et alertes (D-27, D-28, D-30)
SEUIL_ALERTE = 80  # en % du plafond : « presque atteint » à partir de là
MARGE_PLAFOND = 10  # en % ajoutés à la prévision pour proposer un plafond
ARRONDI_PLAFOND = 500  # en FCFA, vers le haut
ALERTES_VISIBLES = 3  # les plus graves ; les suivantes sont repliées, pas supprimées

# Tableau de bord (D-29)
MOIS_EVOLUTION_MIN = 6  # un seul mois ne montrerait aucune évolution
MOIS_EVOLUTION_MAX = 24  # au-delà, la page deviendrait illisible
CATEGORIES_VISIBLES = 5  # les plus chères ; les suivantes sont repliées, pas supprimées
DERNIERES_OPERATIONS = 5

# Recherche dans les transactions (D-31)
RECHERCHE_MAX = 100  # caractères : plus long que tout nom de commerce, assez court pour rester rapide
