"""Plafonds mensuels fixés par l'utilisateur (D-28) et alertes (D-27). Tout se calcule en entiers, sans arrondi caché."""

from django.contrib.humanize.templatetags.humanize import intcomma
from django.db import transaction

from depenses.models import Categorie, Plafond
from depenses.previsions import prevoir_budget_de
from depenses.releves import LigneInvalide, lire_montant_positif
from ml import config

# Du plus grave au moins grave. « risque » seul : le mois en cours va bien, c'est le suivant qui inquiète
DEPASSE, PRESQUE, RISQUE = GRAVITE = ["depasse", "presque", "risque"]


# --- Plafonds


def plafonds_de(utilisateur):
    return dict(Plafond.objects.pour(utilisateur).values_list("categorie_id", "plafond_mensuel_fcfa"))


def proposer(prevu):
    """Prévision plus 10 %, arrondie aux 500 F supérieurs. Rien pour une dépense prévue à 0."""
    if not prevu:
        return None
    # Une division entière arrondit vers le bas ; les deux signes moins la font arrondir vers le haut
    return -(-prevu * (100 + config.MARGE_PLAFOND) // (100 * config.ARRONDI_PLAFOND)) * config.ARRONDI_PLAFOND


def reste(plafond, depense):
    """Ce qu'il reste du plafond, ou un nombre négatif s'il est dépassé. Seul endroit où cela se calcule."""
    return plafond - depense


def formulaire_de(utilisateur):
    """Une ligne par catégorie de dépense : le plafond enregistré, la prévision et le montant proposé."""
    budget = prevoir_budget_de(utilisateur)
    prevus = {c["code"]: c["prevu"] for c in budget.get("categories", [])}  # vide si l'historique est trop court
    enregistres = plafonds_de(utilisateur)
    lignes = [{"code": c.code, "libelle": c.libelle, "saisie": intcomma(enregistres.get(c.code, "")), "erreur": "",
               "plafond": enregistres.get(c.code), "prevu": prevus.get(c.code), "propose": proposer(prevus.get(c.code))}
              for c in Categorie.objects.filter(type=Categorie.Type.DEPENSE).order_by("libelle")]
    return lignes, budget


def lire_saisie(lignes):
    """Montant de chaque catégorie, ou None sans plafond. Une saisie fausse met son motif sur sa ligne."""
    montants = {}
    for ligne in lignes:
        texte = ligne["saisie"].strip()
        try:
            montants[ligne["code"]] = lire_montant_positif(texte) if texte else None
        except LigneInvalide as erreur:
            ligne["erreur"] = str(erreur)
    return montants


@transaction.atomic
def enregistrer(utilisateur, montants):
    """Remplace les plafonds donnés, tous ou aucun. None retire celui de la catégorie."""
    Plafond.objects.pour(utilisateur).filter(categorie__in=[c for c, m in montants.items() if m is None]).delete()
    # update_conflicts : PostgreSQL crée ou remplace en une fois, même si deux envois arrivent ensemble
    Plafond.objects.bulk_create(
        [Plafond(utilisateur=utilisateur, categorie_id=c, plafond_mensuel_fcfa=m) for c, m in montants.items() if m],
        update_conflicts=True, unique_fields=["utilisateur", "categorie"], update_fields=["plafond_mensuel_fcfa"],
    )


# --- Alertes


def calculer_alertes(libelles, plafonds, depenses, prevus, mois_de_reference):
    """Une alerte au plus par catégorie, la plus grave d'abord. Seul endroit où les alertes se décident.

    depenses : dépense de chaque catégorie sur UN mois, car un plafond est mensuel.
    prevus : prévision du mois suivant, vide si elle n'existe pas.
    mois_de_reference : faux pour un mois passé. « Presque atteint » et le risque à venir n'y ont plus de sens.
    """
    alertes = []
    for code, plafond in plafonds.items():
        depense = depenses.get(code, 0)
        prevu = prevus.get(code, 0)
        risque = mois_de_reference and prevu > plafond
        if depense > plafond:
            etat = DEPASSE
        elif mois_de_reference and depense * 100 >= plafond * config.SEUIL_ALERTE:
            etat = PRESQUE
        elif risque:
            etat = RISQUE
        else:
            continue
        alertes.append({
            "code": code,
            "libelle": libelles[code],
            "etat": etat,
            "plafond": plafond,
            "depense": depense,
            "depassement": max(-reste(plafond, depense), 0),
            "pourcent": depense * 100 // plafond,  # vers le bas : 99,9 % ne s'affiche pas 100 %
            "risque": risque,
            "prevu": prevu if risque else None,
        })
    return sorted(alertes, key=lambda a: (GRAVITE.index(a["etat"]), -a["depassement"], -a["pourcent"], a["libelle"]))
