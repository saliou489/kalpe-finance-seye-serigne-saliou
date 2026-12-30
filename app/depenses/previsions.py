"""Budget du mois suivant (EF7). Le calcul est dans ml/prevision.py, le même que pour le fichier noté."""

from functools import lru_cache

from django.db.models import Max, Min, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone

from depenses.models import Categorie, Transaction
from ml import config

# Affichées sur la page et données par l'API : une prévision sans ses limites tromperait l'utilisateur
LIMITES = [
    "Dépenses rares : une dépense absente plus d'un mois sur deux (souvent la santé ou la formation) est prévue à 0 dans "
    "sa catégorie. Elle ne compte que dans les « Imprévus ».",
    "Fêtes : l'application connaît les mois habituellement chers, pas la date de chaque fête. Quand la Korité, la "
    "Tabaski ou le Magal change de mois, la prévision se trompe.",
    "Historique court : avec moins d'un an de relevés, la prévision est moins sûre.",
    "Relevés non importés : une dépense en espèces, un relevé oublié ou un mois incomplet font baisser la prévision. Les "
    "opérations « Non classée » ne sont pas comptées.",
]


# Une fois par processus : le fichier est versionné, il ne change pas pendant que l'application tourne
@lru_cache(maxsize=1)
def charger_effets():
    import pandas as pd

    effets = pd.read_csv(config.EFFETS_MOIS, index_col="categorie", encoding="utf-8")
    return effets.rename(columns=int)  # les mois 1 à 12, et non du texte


def depenses_mensuelles(utilisateur, categories, mois):
    """Table de cet utilisateur : une ligne par catégorie de dépense, une colonne par mois, zéros compris."""
    import pandas as pd

    from ml import prevision

    sommes = (Transaction.objects.pour(utilisateur).filter(sens="debit", categorie__in=categories)
              .annotate(debut=TruncMonth("date_heure")).values_list("categorie_id", "debut")
              .annotate(montant=Sum("montant_fcfa")))
    lignes = [(code, pd.Period(debut.date(), "M"), montant) for code, debut, montant in sommes]
    depenses = pd.DataFrame(lignes, columns=["categorie", "mois", "montant_fcfa"])
    return prevision.construire_table(depenses, pd.Index([c.code for c in categories], name="categorie"), mois)


def prevoir_budget_de(utilisateur):
    """Prévision du mois qui suit la dernière opération, recalculée à chaque demande : une correction compte aussitôt.

    `mois_manquants` au-dessus de 0 : l'historique est trop court, et rien d'autre n'est rendu.
    """
    bornes = Transaction.objects.pour(utilisateur).aggregate(premiere=Min("date_heure"), derniere=Max("date_heure"))
    if bornes["premiere"] is None:
        return {"mois_manquants": config.MOIS_MINIMUM}

    # Importé ici : pandas est long à charger, et migrate ou creer_demo n'en ont pas besoin
    import pandas as pd

    from ml import prevision

    premier, dernier = [pd.Period(timezone.localtime(bornes[b]).date(), "M") for b in ("premiere", "derniere")]
    mois = pd.period_range(premier, dernier, freq="M")  # un mois sans opération au milieu compte, avec 0
    if len(mois) < config.MOIS_MINIMUM:
        return {"mois_manquants": config.MOIS_MINIMUM - len(mois)}

    categories = list(Categorie.objects.filter(type=Categorie.Type.DEPENSE))
    table = depenses_mensuelles(utilisateur, categories, mois)
    prevus, imprevus, total = prevision.prevoir_budget(table, charger_effets(), dernier + 1)
    lignes = [{"code": c.code, "libelle": c.libelle, "prevu": int(prevus[c.code]),
               "dernier": int(table.loc[c.code, dernier])} for c in categories]
    return {
        "mois_manquants": 0,
        "mois_prevu": (dernier + 1).start_time.date(),
        "dernier_mois": dernier.start_time.date(),
        "nb_mois": len(mois),
        "categories": sorted(lignes, key=lambda ligne: (-ligne["prevu"], ligne["libelle"])),
        "imprevus": imprevus,
        "total_prevu": total,
        "total_dernier": sum(ligne["dernier"] for ligne in lignes),
    }
