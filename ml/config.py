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

# Une fête qui tombe dans les 10 premiers jours se prépare surtout le mois d'avant
FETE_DEBUT_DE_MOIS = 10
