"""Baseline : classer par mots-clés, sans rien apprendre. Le modèle doit faire mieux que ces règles.

Mots choisis en lisant des libellés du train seulement, jamais ceux du test. Aucun nom de commerce :
une règle qui énumère les commerces un par un ne serait plus une règle, mais une copie du train.
"""

import re

from ml.libelles import normaliser_colonne

# Mots sans accents ni majuscules, comme les libellés normalisés. La première catégorie trouvée gagne,
# donc l'ordre compte : « Recharge Woyofal » est de l'électricité, « Recharge » seul est du téléphone,
# « Commission retrait » est un frais et non un retrait
MOTS_CLES = {
    "FACTURE": ["woyofal", "senelec", "seneau", "eau", "compteur", "kwh"],
    "FRAIS": ["frais", "agios", "commission", "cotisation carte"],
    "RETRAIT": ["retrait"],
    "EPARGNE": ["epargne", "tontine", "natt", "mutuelle", "cotisation", "versement plan",
                "caisse femmes"],
    "LOGEM": ["loyer", "syndic", "caution", "bailleur", "location", "immobiliere", "chambre", "appart"],
    "TELECOM": ["pass", "internet", "fibre", "forfait", "appels", "credit", "recharge"],
    "SANTE": ["pharmacie", "clinique", "cabinet", "dr", "labo", "opticien", "consultation", "ordonnance"],
    "EDUC": ["ecole", "scolarite", "formation", "inscription", "cours", "librairie", "institut", "langues"],
    "LOISIR": ["cinema", "streaming", "concert", "match", "sport", "plage", "jeux", "tv", "abonnement",
               "sortie", "marketplace"],
    "HABILL": ["tissu", "tissus", "tailleur", "couture", "coiffure", "tresses", "chaussures", "cosmetiques",
               "pret-a-porter"],
    "RESTO": ["restaurant", "dibiterie", "tangana", "pizzeria", "cafe", "fast food", "repas", "dejeuner",
              "thieboudienne"],
    "TRANSP": ["taxi", "vtc", "bus", "carburant", "station", "garage", "covoiturage", "clando", "moto", "course"],
    "ALIM": ["boutique", "marche", "superette", "alimentation", "boulangerie", "boucherie", "mini market",
             "grande surface", "hyper", "courses", "riz", "legumes", "poisson"],
    "FAMILLE": ["maman", "baye", "frere", "famille", "maison", "popote", "ndogou", "cadeau", "aide", "mariage",
                "bapteme", "deuil", "tabaski"],
}

# Mots entiers seulement : « course » (taxi) ne doit pas reconnaître « courses » (nourriture)
MOTIFS = {code: re.compile(r"\b(?:" + "|".join(mots) + r")\b") for code, mots in MOTS_CLES.items()}

# Sans mot-clé : un envoi d'argent va le plus souvent à un proche, un achat à l'alimentation
ENVOI = re.compile(r"\b(?:transfert|envoi)\b")
ENVOI_PAR_DEFAUT, ACHAT_PAR_DEFAUT = "FAMILLE", "ALIM"


def classer_libelle(libelle_normalise):
    """Catégorie d'un débit d'après ses mots."""
    for code, motif in MOTIFS.items():
        if motif.search(libelle_normalise):
            return code
    return ENVOI_PAR_DEFAUT if ENVOI.search(libelle_normalise) else ACHAT_PAR_DEFAUT


def predire(t):
    """Une catégorie par ligne. L'argent qui entre est un revenu, quel que soit le libellé."""
    libelles = normaliser_colonne(t["libelle"])
    par_libelle = libelles.map({texte: classer_libelle(texte) for texte in libelles.unique()})
    return par_libelle.mask(t["sens"] == "credit", "REVENU")
