"""Lecture des relevés Wave, Orange Money et banque : un fichier entre, des opérations et des rejets sortent.

Aucun accès à la base ni à Django : ces fonctions se testent seules.
"""

import codecs
import csv
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone

# Limites de la base : les vérifier ici donne un motif clair au lieu d'une erreur de PostgreSQL
REFERENCE_MAX = 50
TYPE_MAX = 30
LIBELLE_MAX = 255
MONTANT_MAX = 2_147_483_647
ANNEES = range(2000, 2100)

# Espaces insécable, fin et fin insécable : invisibles à l'écran, mais fréquents dans les montants
ESPACES = str.maketrans({"\u00a0": " ", "\u2009": " ", "\u202f": " "})
# Les espaces ne sont permis qu'entre les milliers : « 12 34 » est une erreur, pas 1 234
MONTANT = re.compile(r"([+-]?)([0-9]{1,3}(?: [0-9]{3})+|[0-9]+)(?:[.,]([0-9]{1,2}))?(?: ?FCFA)?")


class FichierRefuse(ValueError):
    """Le fichier entier est inutilisable. Le message est montré à l'utilisateur."""


class LigneInvalide(ValueError):
    """Une seule ligne est inutilisable. Le message est le motif du rejet."""


@dataclass(frozen=True)
class Operation:
    reference: str  # vide pour la banque
    date_heure: datetime
    libelle: str
    type_operation: str  # vide pour Wave et la banque
    montant_fcfa: int  # toujours positif
    sens: str


@dataclass(frozen=True)
class Rejet:
    numero_ligne: int  # celui que montre un éditeur de texte
    contenu: str
    motif: str


@dataclass
class Releve:
    source: str
    operations: list[Operation] = field(default_factory=list)
    rejets: list[Rejet] = field(default_factory=list)


# --- Lecture d'une valeur


def lire_montant(texte):
    """Lit « -6000 », « 5 000 FCFA » ou « 22 500,00 » et rend un entier, signe compris."""
    lu = MONTANT.fullmatch(texte.translate(ESPACES).strip())
    if not lu:
        raise LigneInvalide("Montant illisible")
    signe, entier, centimes = lu.groups()
    if centimes and int(centimes):
        raise LigneInvalide("Montant avec centimes")  # le franc CFA n'en a pas : ne pas arrondir en silence
    entier = entier.replace(" ", "").lstrip("0")
    if not entier:
        raise LigneInvalide("Montant nul")
    if len(entier) > 10 or int(entier) > MONTANT_MAX:
        raise LigneInvalide("Montant trop grand")
    return -int(entier) if signe == "-" else int(entier)


def lire_montant_positif(texte):
    """Quand une colonne donne déjà le sens, un signe moins rend la ligne ambiguë."""
    montant = lire_montant(texte)
    if montant < 0:
        raise LigneInvalide("Montant négatif")
    return montant


def lire_date(texte, modele):
    try:
        date = datetime.strptime(texte, modele)
    except ValueError:
        raise LigneInvalide("Date illisible") from None
    if date.year not in ANNEES:
        raise LigneInvalide("Date impossible")
    return date.replace(tzinfo=timezone.utc)  # Dakar est à l'heure UTC toute l'année


def lire_texte(texte, nom, maximum):
    if not texte:
        raise LigneInvalide(f"{nom} vide")
    if len(texte) > maximum:
        raise LigneInvalide(f"{nom} trop long")
    return texte


# --- Lecture d'une ligne, un lecteur par format


def lire_wave(champs):
    reference, date, libelle, montant, devise = champs
    if devise != "XOF":
        raise LigneInvalide("Devise autre que XOF")
    montant_signe = lire_montant(montant)
    return Operation(
        reference=lire_texte(reference, "Identifiant", REFERENCE_MAX),
        date_heure=lire_date(date, "%Y-%m-%dT%H:%M:%SZ"),
        libelle=lire_texte(libelle, "Libellé", LIBELLE_MAX),
        type_operation="",
        montant_fcfa=abs(montant_signe),
        sens="debit" if montant_signe < 0 else "credit",
    )


def lire_orange_money(champs):
    reference, date, type_operation, libelle, sens, montant = champs
    if sens not in ("Débit", "Crédit"):
        raise LigneInvalide("Sens inconnu")
    if len(type_operation) > TYPE_MAX:  # vide est permis : l'opération reste utile sans lui
        raise LigneInvalide("Type d'opération trop long")
    return Operation(
        reference=lire_texte(reference, "Identifiant", REFERENCE_MAX),
        date_heure=lire_date(date, "%d/%m/%Y %H:%M"),
        libelle=lire_texte(libelle, "Libellé", LIBELLE_MAX),
        type_operation=type_operation,
        montant_fcfa=lire_montant_positif(montant),
        sens="debit" if sens == "Débit" else "credit",
    )


def lire_banque(champs):
    date, libelle, debit, credit = champs
    if debit and credit:
        raise LigneInvalide("Débit et crédit remplis")
    if not debit and not credit:
        raise LigneInvalide("Débit et crédit vides")
    return Operation(
        reference="",
        date_heure=lire_date(date, "%d/%m/%Y"),
        libelle=lire_texte(libelle, "Libellé", LIBELLE_MAX),
        type_operation="",
        montant_fcfa=lire_montant_positif(debit or credit),
        sens="debit" if debit else "credit",
    )


# --- Lecture d'un fichier


@dataclass(frozen=True)
class Format:
    source: str  # valeur de la colonne « source » des données
    encodage: str
    separateur: str
    ligne_colonnes: int  # numéro de la ligne qui porte les noms de colonnes
    colonnes: list[str]
    lire: Callable


# Le BOM de la banque est retiré avant la lecture : il reste de l'UTF-8 ordinaire
FORMATS = [
    Format("Wave", "utf-8", ",", 1,
           ["Transaction ID", "Timestamp", "Description", "Amount", "Currency"], lire_wave),
    Format("Orange Money", "cp1252", ";", 1,
           ["Référence", "Date", "Opération", "Libellé", "Sens", "Montant"], lire_orange_money),
    Format("Banque", "utf-8", ";", 4,
           ["Date opération", "Libellé", "Débit", "Crédit"], lire_banque),
]


def decouper(ligne, fmt):
    """Décode et découpe une seule ligne : un guillemet oublié ou un octet abîmé ne touche pas les suivantes."""
    try:
        champs = next(csv.reader([ligne.decode(fmt.encodage)], delimiter=fmt.separateur))
    except UnicodeDecodeError:
        raise LigneInvalide("Caractères illisibles") from None
    except csv.Error:
        raise LigneInvalide("Ligne illisible") from None
    if len(champs) != len(fmt.colonnes):
        raise LigneInvalide("Nombre de colonnes incorrect")
    return [champ.strip() for champ in champs]


def reconnaitre_format(lignes):
    """Cherche les noms de colonnes attendus, dans l'encodage attendu. Le nom du fichier ne compte pas."""
    for fmt in FORMATS:
        try:
            if decouper(lignes[fmt.ligne_colonnes - 1], fmt) == fmt.colonnes:
                return fmt
        except (IndexError, LigneInvalide):
            continue
    raise FichierRefuse("Format non reconnu : ce n'est pas un relevé Wave, Orange Money ou banque.")


def lire_releve(contenu, aujourd_hui=None):
    """Lit les octets d'un relevé. Lève FichierRefuse si rien n'est exploitable.

    aujourd_hui : date du jour. Les tests la choisissent ; sans elle, l'horloge la donne.
    """
    aujourd_hui = aujourd_hui or datetime.now(timezone.utc).date()  # UTC, donc l'heure de Dakar
    contenu = contenu.removeprefix(codecs.BOM_UTF8)
    if not contenu.strip():
        raise FichierRefuse("Le fichier est vide.")
    if b"\0" in contenu:  # jamais présent dans un CSV, presque toujours dans une image, un zip ou un Excel
        raise FichierRefuse("Ce fichier n'est pas un fichier texte CSV.")
    lignes = contenu.splitlines()
    fmt = reconnaitre_format(lignes)
    releve = Releve(fmt.source)
    for numero, ligne in enumerate(lignes[fmt.ligne_colonnes:], start=fmt.ligne_colonnes + 1):
        if not ligne.strip():
            continue  # ligne blanche, souvent en fin de fichier : aucune opération n'est perdue
        try:
            operation = fmt.lire(decouper(ligne, fmt))
            # Au jour près : la banque ne donne pas d'heure, et un relevé du jour même est permis (D-15)
            if operation.date_heure.date() > aujourd_hui:
                raise LigneInvalide("Date dans le futur")
            releve.operations.append(operation)
        except LigneInvalide as erreur:
            releve.rejets.append(Rejet(numero, ligne.decode(fmt.encodage, errors="replace"), str(erreur)))
    if not releve.operations and not releve.rejets:
        raise FichierRefuse("Ce relevé ne contient aucune opération.")
    return releve


# --- Doublons (D-13)


def cles_doublon(releve):
    """Une clé par opération. Deux opérations de même clé n'en font qu'une."""
    if releve.source != "Banque":
        return [o.reference for o in releve.operations]
    vues = Counter()
    cles = []
    for o in releve.operations:
        # Libellé tel qu'écrit : sa version normalisée perd les chiffres et confondrait deux numéros
        identite = (f"{o.date_heure:%Y-%m-%d}", o.sens, o.montant_fcfa, o.libelle)
        vues[identite] += 1
        date, sens, montant, libelle = identite
        # Le rang distingue deux achats identiques ; il est le même quand on relit le même relevé
        cles.append(f"{date}|{sens}|{montant}|{vues[identite]}|{libelle}")
    return cles
