"""Correction apprise (D-20) : reconnaître un commerce déjà corrigé par l'utilisateur, malgré les variantes.

Sans Django : le rejeu noté (ml/rejouer.py) et l'application utilisent exactement cette règle.
Une mémoire appartient à un seul utilisateur ; elle ne connaît que ce qu'on lui a donné, jamais la suite.
"""

import re
from collections import Counter
from difflib import SequenceMatcher
from functools import lru_cache
from typing import NamedTuple

from ml import config
from ml.libelles import FACON_DE_PAYER, normaliser_libelle

NUMERO_MASQUE = re.compile(r"\d*\*[\d*]*")  # « 78*****34 », que la normalisation efface
PETIT_NUMERO = re.compile(r"\d+")  # les grands sont déjà retirés (D-16)
PERSONNE = re.compile(r"\b[a-z]\.")  # l'initiale de « Aminata T. »

# Seuls, ces mots disent comment l'argent a bougé, pas chez qui : « envoi » ne désigne personne
MOTS_D_OPERATION = {"envoi", "transfert", "virement", "vir", "depot", "recu", "retrait", "paiement", "achat", "cb",
                    "recharge", "credit"}


class Commerce(NamedTuple):
    nom: str
    groupe: tuple  # deux commerces de groupes différents ne sont jamais comparés
    exact: bool  # le nom doit être identique : une ressemblance ne suffit pas


@lru_cache(maxsize=config.LIBELLES_EN_CACHE)
def lire_commerce(libelle):
    """Ce qui identifie le commerce d'un libellé brut, ou None si le nom est trop pauvre pour en désigner un."""
    nom = FACON_DE_PAYER.sub("", normaliser_libelle(libelle))
    masques = tuple(NUMERO_MASQUE.findall(libelle))
    if not masques and set(nom.split()) <= MOTS_D_OPERATION:  # vrai aussi pour un nom vide
        return None
    # Une personne ou un numéro n'est pas un commerce : « Transfert à Awa S. » et « Transfert à Awa D. » se
    # ressemblent à 94 %, et le motif ajouté (« loyer », « taxi ») change le sens de l'envoi
    exact = bool(masques or PERSONNE.search(nom))
    return Commerce(nom, (tuple(PETIT_NUMERO.findall(nom)), masques, exact), exact)


@lru_cache(maxsize=config.COMPARAISONS_EN_CACHE)
def ressemblance(nom, autre, seuil=config.SEUIL_COMMERCE):
    """De 0 (rien en commun) à 1 (identiques, ou l'un contenu dans l'autre). Rend 0 si le seuil est hors d'atteinte."""
    court, long = sorted([nom, autre], key=len)
    # Calcul rapide d'abord : sans assez de lettres communes, inutile de comparer l'ordre des lettres
    if sum((Counter(court) & Counter(long)).values()) < seuil * len(court):
        return 0.0
    comparaison = SequenceMatcher(None, "", court, autojunk=False)
    # Un quartier s'ajoute parfois au nom : on cherche aussi le nom court à l'intérieur du long.
    # Pas pour un seul mot : « taxi » se trouverait dans « taxi faye », « taxi sy »...
    decalages = range(len(long) - len(court) + 1) if " " in court else []
    meilleure = 0.0
    for morceau in [long] + [long[i:i + len(court)] for i in decalages]:
        comparaison.set_seq1(morceau)
        if comparaison.quick_ratio() > meilleure:  # maximum possible, plus rapide à calculer
            meilleure = max(meilleure, comparaison.ratio())
    return meilleure


class Memoire:
    """Les corrections d'un utilisateur, données de la plus ancienne à la plus récente : (libellé, valeur, sens).

    La valeur retenue est libre : une catégorie pour le rejeu, une ligne de la base pour l'application.
    Le sens sépare achats et revenus (D-23) : « VIR recu ETS SARR » n'est pas un achat chez « Ets Sarr ».
    Par défaut un débit : les corrections fournies n'ont pas de sens et sont toutes des paiements.
    """

    def __init__(self, corrections=(), seuil=config.SEUIL_COMMERCE):
        self.seuil = seuil
        self.groupes = {}  # (sens, groupe) -> {nom: (rang, valeur)}
        self.rang = 0
        for correction in corrections:
            self.retenir(*correction)

    def retenir(self, libelle, valeur, sens="debit"):
        commerce = lire_commerce(libelle)
        if commerce:
            self.rang += 1
            self.groupes.setdefault((sens, commerce.groupe), {})[commerce.nom] = (self.rang, valeur)

    def meilleure(self, libelle, sens="debit"):
        """(ressemblance, valeur) de la correction la plus ressemblante, ou (0, None).

        À égalité, un nom identique passe avant un nom seulement contenu dans l'autre, puis la plus récente gagne.
        """
        commerce = lire_commerce(libelle)
        connus = self.groupes.get((sens, commerce.groupe), {}) if commerce else {}
        if commerce and commerce.exact:
            return (1.0, connus[commerce.nom][1]) if commerce.nom in connus else (0.0, None)
        score, _, _, valeur = max(
            ((ressemblance(commerce.nom, nom, self.seuil), nom == commerce.nom, rang, valeur)
             for nom, (rang, valeur) in connus.items()),
            key=lambda candidat: candidat[:3], default=(0.0, False, 0, None))
        return (score, valeur) if score >= self.seuil else (0.0, None)

    def chercher(self, libelle, sens="debit"):
        """La valeur à appliquer à ce libellé, ou None."""
        return self.meilleure(libelle, sens)[1]
