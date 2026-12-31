"""Tableau de bord (EF8, D-29) : périodes, totaux et alertes. La page et l'API reçoivent le même résultat."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from django.db.models import Max, Min, Q, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone
from django.utils.formats import date_format

from depenses.models import Categorie, Transaction
from depenses.plafonds import calculer_alertes, plafonds_de
from depenses.previsions import prevoir_budget_de
from depenses.releves import ANNEES
from ml import config

PERIODES = {"mois": 1, "3mois": 3, "6mois": 6}  # en mois, jusqu'au mois de référence compris


class PeriodeFausse(ValueError):
    """Le filtre de dates est inutilisable. Le message est montré à l'utilisateur."""


# --- Périodes


def ajouter_mois(jour, nombre):
    """Premier jour du mois situé `nombre` mois plus tard, ou plus tôt si le nombre est négatif."""
    annee, mois = divmod(jour.year * 12 + jour.month - 1 + nombre, 12)
    return date(annee, mois + 1, 1)


@dataclass(frozen=True)
class Periode:
    debut: date
    fin: date  # comprise

    @property
    def nb_mois_entiers(self):
        """0 si la période commence ou finit au milieu d'un mois."""
        if self.debut.day != 1 or (self.fin + timedelta(days=1)).day != 1:
            return 0
        return (self.fin.year - self.debut.year) * 12 + self.fin.month - self.debut.month + 1

    def precedente(self):
        """Même durée, juste avant : en mois si la période est faite de mois entiers, sinon en jours."""
        if self.nb_mois_entiers:
            debut = ajouter_mois(self.debut, -self.nb_mois_entiers)
        else:
            debut = self.debut - (self.fin - self.debut) - timedelta(days=1)
        return Periode(debut, self.debut - timedelta(days=1))

    def __str__(self):
        if not self.nb_mois_entiers:
            if self.debut == self.fin:
                return f"le {date_format(self.debut, 'j F Y')}"
            return f"du {date_format(self.debut, 'j F Y')} au {date_format(self.fin, 'j F Y')}"
        dernier = date_format(self.fin, "F Y")
        if self.nb_mois_entiers == 1:
            return dernier
        meme_annee = self.debut.year == self.fin.year
        return f"{date_format(self.debut, 'F' if meme_annee else 'F Y')} à {dernier}"


def mois_entiers(dernier_mois, nombre):
    """Les `nombre` mois qui finissent avec `dernier_mois`."""
    return Periode(ajouter_mois(dernier_mois, 1 - nombre), ajouter_mois(dernier_mois, 1) - timedelta(days=1))


def lire_dates(parametres):
    """Période « du ... au ... » de l'adresse. Lève PeriodeFausse avec un message clair."""
    try:
        debut, fin = [datetime.strptime(parametres.get(nom, ""), "%Y-%m-%d").date() for nom in ("du", "au")]
    except ValueError:
        raise PeriodeFausse("Dates illisibles : choisissez une date de début et une date de fin.") from None
    if debut.year not in ANNEES or fin.year not in ANNEES:
        raise PeriodeFausse(f"Dates impossibles : l'année doit être entre {ANNEES[0]} et {ANNEES[-1]}.")
    if debut > fin:
        raise PeriodeFausse("La date de début est après la date de fin.")
    return Periode(debut, fin)


def lire_periode(parametres, mois_de_reference):
    """Période demandée dans l'adresse ; sans rien, le mois de référence."""
    choix = parametres.get("periode", "mois")
    if choix == "dates":
        return lire_dates(parametres)
    if choix not in PERIODES:
        raise PeriodeFausse("Période inconnue : choisissez-en une dans la liste.")
    return mois_entiers(mois_de_reference, PERIODES[choix])


# --- Lecture de la base


def operations_de(utilisateur, periode):
    return Transaction.objects.pour(utilisateur).entre(periode.debut, periode.fin)


def depenses_par_categorie(utilisateur, periode):
    """Au plus 12 montants : PostgreSQL fait les additions."""
    return dict(operations_de(utilisateur, periode).depenses().values_list("categorie_id").annotate(Sum("montant_fcfa")))


def historique(utilisateur):
    """Jours de la première et de la dernière opération. (None, None) pour un compte vide."""
    bornes = Transaction.objects.pour(utilisateur).aggregate(premiere=Min("date_heure"), derniere=Max("date_heure"))
    return [jour and timezone.localtime(jour).date() for jour in (bornes["premiere"], bornes["derniere"])]


# --- Parties du tableau de bord


def comparer(utilisateur, periode, total, premier_jour, dernier_jour):
    """Écart avec la période d'avant. Pas d'écart si l'une des deux n'a pas de relevés : il serait trompeur."""
    avant = periode.precedente()
    # Après la dernière opération, 0 F ne veut pas dire « rien dépensé » mais « rien importé »
    rien_importe = periode.debut > dernier_jour
    bilan = {"en_lettres": str(avant), "debut": avant.debut, "fin": avant.fin, "disponible": False,
             "rien_importe": rien_importe}
    if rien_importe or avant.debut < premier_jour.replace(day=1):
        return bilan
    depenses = sum(depenses_par_categorie(utilisateur, avant).values())
    ecart = total - depenses
    return bilan | {"disponible": True, "depenses": depenses, "ecart": ecart,
                    "ecart_pourcent": round(100 * ecart / depenses) if depenses else None}


def evolution(utilisateur, periode, dernier_mois, premier_jour):
    """Dépense de chaque mois entier, au moins 6 mois quand les relevés remontent assez loin."""
    nombre = (dernier_mois.year - periode.debut.year) * 12 + dernier_mois.month - periode.debut.month + 1
    depuis = (dernier_mois.year - premier_jour.year) * 12 + dernier_mois.month - premier_jour.month + 1
    nombre = max(min(max(nombre, config.MOIS_EVOLUTION_MIN), depuis, config.MOIS_EVOLUTION_MAX), 1)
    fenetre = mois_entiers(dernier_mois, nombre)
    sommes = (operations_de(utilisateur, fenetre).depenses().annotate(debut=TruncMonth("date_heure"))
              .values_list("debut").annotate(Sum("montant_fcfa")))
    montants = {timezone.localtime(debut).date(): montant for debut, montant in sommes}
    mois = [ajouter_mois(fenetre.debut, i) for i in range(nombre)]
    plus_haut = max(montants.values(), default=0) or 1
    return [{"mois": m, "montant": montants.get(m, 0), "longueur": 100 * montants.get(m, 0) // plus_haut,
             # Un mois touché en partie par des dates au choix compte comme choisi
             "choisi": periode.debut <= mois_entiers(m, 1).fin and m <= periode.fin} for m in mois]


def fetes_par_mois():
    """{premier jour du mois: fête}, au mois où l'on dépense pour elle. Même règle que le constat 2."""
    # Importés ici : pandas est long à charger, et migrate n'en a pas besoin
    import pandas as pd

    from ml.exploration import mois_de_preparation

    return {mois_de_preparation(pd.Timestamp(jour)).start_time.date(): fete.split()[0]  # « Magal » tient dans une colonne
            for jour, fete in config.DATES_FETES.items()}


def colonnes_du_graphique(evolution, prevision):
    """Colonnes de la page : les mois dépensés, avec leur fête, puis le mois prévu s'il les suit. L'API ne change pas."""
    fetes = fetes_par_mois()
    colonnes = [m | {"fete": fetes.get(m["mois"], ""), "prevu": False} for m in evolution]
    if prevision and prevision["mois"] == ajouter_mois(evolution[-1]["mois"], 1):
        # Pas de fête sur le mois prévu : la prévision ne l'ajoute pas (D-12), l'écrire ferait croire le contraire
        colonnes.append({"mois": prevision["mois"], "montant": prevision["total"], "choisi": False, "fete": "", "prevu": True})
    plus_haut = max(c["montant"] for c in colonnes) or 1  # le mois prévu peut être le plus cher
    # + 500 : la moitié s'arrondit toujours vers le haut ; round() la donnerait au chiffre pair
    return [c | {"hauteur": 100 * c["montant"] // plus_haut, "milliers": (c["montant"] + 500) // 1000} for c in colonnes]


def depenses_du_dernier_mois(utilisateur):
    """(mois de référence, dépense de chaque catégorie), pour situer les plafonds. (None, {}) pour un compte vide."""
    dernier_jour = historique(utilisateur)[1]
    if dernier_jour is None:
        return None, {}
    reference = dernier_jour.replace(day=1)
    return reference, depenses_par_categorie(utilisateur, mois_entiers(reference, 1))


def construire_tableau(utilisateur, parametres):
    """Tout le contenu de la page. Lève PeriodeFausse si le filtre de l'adresse est faux."""
    premier_jour, dernier_jour = historique(utilisateur)
    if dernier_jour is None:
        return {"mois_de_reference": None}
    reference = dernier_jour.replace(day=1)
    periode = lire_periode(parametres, reference)
    depenses = depenses_par_categorie(utilisateur, periode)
    total = sum(depenses.values())

    # Un plafond est mensuel : les alertes portent sur le dernier mois de la période, sans dépasser celui de référence
    mois_alertes = min(periode.fin.replace(day=1), reference)
    est_reference = mois_alertes == reference
    un_mois = mois_entiers(mois_alertes, 1)
    depenses_du_mois = depenses if periode == un_mois else depenses_par_categorie(utilisateur, un_mois)

    libelles = dict(Categorie.objects.filter(type=Categorie.Type.DEPENSE).values_list("code", "libelle"))
    plafonds = plafonds_de(utilisateur)
    budget = prevoir_budget_de(utilisateur)
    prevus = {c["code"]: c["prevu"] for c in budget.get("categories", [])}
    alertes = calculer_alertes(libelles, plafonds, depenses_du_mois, prevus, est_reference)
    etats = {a["code"]: a["etat"] for a in alertes}

    lignes = []
    for code in depenses.keys() | plafonds.keys():
        plafond, montant, du_mois = plafonds.get(code), depenses.get(code, 0), depenses_du_mois.get(code, 0)
        lignes.append({
            "code": code, "libelle": libelles[code], "montant": montant,
            "part": round(100 * montant / total, 1) if total else 0,
            "plafond": plafond, "depense_du_mois": du_mois,
            "pourcent_plafond": du_mois * 100 // plafond if plafond else None,
            "etat": etats.get(code, ""),
        })

    operations = operations_de(utilisateur, periode)
    a_part = operations.aggregate(
        revenus=Sum("montant_fcfa", filter=Q(sens="credit", categorie__type=Categorie.Type.REVENU), default=0),
        epargne=Sum("montant_fcfa", filter=Q(sens="debit", categorie="EPARGNE"), default=0),
        retraits=Sum("montant_fcfa", filter=Q(sens="debit", categorie="RETRAIT"), default=0),
    )
    return {
        "mois_de_reference": reference,
        "derniere_operation": dernier_jour,
        "periode": {"debut": periode.debut, "fin": periode.fin, "en_lettres": str(periode),
                    "mois_entiers": periode.nb_mois_entiers},
        "total_depenses": total,
        "comparaison": comparer(utilisateur, periode, total, premier_jour, dernier_jour),
        "premiere_operation": premier_jour,
        **a_part,
        "mois_des_alertes": mois_alertes,
        "alertes": alertes,
        "nb_plafonds": len(plafonds),
        "categories": sorted(lignes, key=lambda ligne: (-ligne["montant"], ligne["libelle"])),
        "evolution": evolution(utilisateur, periode, mois_alertes, premier_jour),
        "a_verifier": operations.a_verifier().count(),
        "non_classees": operations.filter(categorie=None).count(),
        "prevision": None if budget["mois_manquants"] else
                     {"mois": budget["mois_prevu"], "total": budget["total_prevu"]},
    }
