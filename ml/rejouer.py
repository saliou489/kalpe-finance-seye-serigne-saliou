"""Rejoue les corrections dans l'ordre des dates et écrit predictions/corrections_rejeu.csv (cahier §6.2).

Lancement : python -m ml.rejouer (après python -m ml.nettoyage), environ 20 secondes.
Affiche aussi les mesures du rapport : taux d'apprentissage, effet du seuil, opérations touchées à tort.
"""

import pandas as pd
from joblib import Parallel, delayed

from ml import audit, config
from ml.libelles import nommer_commerce
from ml.preferences import Memoire

SORTIE = config.PREDICTIONS / "corrections_rejeu.csv"


def rejouer(corrections, seuil=config.SEUIL_COMMERCE):
    """Avant chaque ligne, la mémoire ne contient que les corrections antérieures du même utilisateur.

    `comptee` est faux pour la première correction d'un couple (initiale, corrigée) : elle n'est pas devinable.
    Dans ce cas, et quand rien n'est reconnu, on propose la catégorie initiale, comme le demande le cahier.
    """
    lignes = []
    ordre = corrections.assign(nom=nommer_commerce(corrections["libelle"])).sort_values(
        ["date_correction", "transaction_id"])
    for _, siennes in ordre.groupby("user_id"):
        memoire, noms, couples = Memoire(seuil=seuil), {}, set()
        for c in siennes.itertuples():
            score, trouvee = memoire.meilleure(c.libelle)
            couple = (c.categorie_initiale, c.categorie_corrigee)
            comptee = couple in couples
            lignes.append({"index": c.Index, "comptee": comptee, "score": score, "trouvee": trouvee,
                           "meme_nom": noms.get(c.nom),
                           "categorie_proposee": trouvee if comptee and trouvee else c.categorie_initiale})
            # Retenue après la réponse seulement : une ligne ne s'aide jamais elle-même
            memoire.retenir(c.libelle, c.categorie_corrigee)
            noms[c.nom] = c.categorie_corrigee
            couples.add(couple)
    # L'ordre du fichier fourni est gardé
    return corrections.join(pd.DataFrame(lignes).set_index("index"))


# --- Mesures ----------------------------------------------------------------

def taux(rejeu, colonne="categorie_proposee", seuil=0):
    """Part des lignes comptées où la bonne catégorie est proposée."""
    comptees = rejeu[rejeu["comptee"]]
    return ((comptees[colonne] == comptees["categorie_corrigee"]) & (comptees["score"] >= seuil)).mean()


def chercher_touchees(siennes, operations, seuil):
    """Opérations d'un utilisateur auxquelles ses corrections antérieures donneraient une autre catégorie."""
    memoire, touchees = Memoire(seuil=seuil), []
    corrections = siennes.sort_values(["date_correction", "transaction_id"]).itertuples()
    suivante = next(corrections, None)
    for o in operations.sort_values("date_heure").itertuples():
        while suivante and suivante.date_correction < o.date_heure:
            memoire.retenir(suivante.libelle, (suivante.categorie_initiale, suivante.categorie_corrigee))
            suivante = next(corrections, None)
        score, trouvee = memoire.meilleure(o.libelle, o.sens)
        if trouvee and trouvee[1] != o.categorie:
            touchees.append({"libelle": o.libelle, "categorie": o.categorie, "donnee": trouvee[1], "score": score,
                             "meme_depart": trouvee[0] == o.categorie})
    return touchees


def autres_operations(t, corrections):
    """Opérations des mêmes utilisateurs, absentes des corrections : elles devraient garder leur catégorie."""
    return t[t["user_id"].isin(corrections["user_id"]) & ~t["transaction_id"].isin(corrections["transaction_id"])
             & (t["categorie"] != "") & (t["libelle"] != "")]


def mesurer_touchees(autres, corrections, seuil):
    par_utilisateur = dict(list(corrections.groupby("user_id")))
    listes = Parallel(n_jobs=5)(delayed(chercher_touchees)(par_utilisateur[u], operations, seuil)
                                for u, operations in autres.groupby("user_id"))
    colonnes = ["libelle", "categorie", "donnee", "score", "meme_depart"]
    return pd.DataFrame([ligne for liste in listes for ligne in liste], columns=colonnes)


def main():
    corrections = audit.charger("corrections_utilisateurs.csv")
    rejeu = rejouer(corrections)
    rejeu[["transaction_id", "categorie_proposee"]].to_csv(SORTIE, index=False, encoding="utf-8", lineterminator="\n")
    print(f"{audit.nombre(len(rejeu))} lignes : {SORTIE.relative_to(config.RACINE)}")
    print(f"Premières fois, non comptées : {audit.nombre((~rejeu['comptee']).sum())}. "
          f"Lignes comptées : {audit.nombre(rejeu['comptee'].sum())}")
    print(f"Taux d'apprentissage : {100 * taux(rejeu):.2f} %. "
          f"Avec le même nom exactement : {100 * taux(rejeu, 'meme_nom'):.2f} %")

    # La correction la plus ressemblante ne dépend pas du seuil : un seul passage au plus bas suffit pour tous
    plus_bas = min(config.SEUILS_ESSAYES)
    au_plus_bas = rejouer(corrections, plus_bas)
    t = pd.read_csv(config.DONNEES_PROPRES / "transactions_train.csv", keep_default_na=False, encoding="utf-8",
                    usecols=["transaction_id", "user_id", "date_heure", "libelle", "categorie", "sens"])
    autres = autres_operations(t, corrections)
    touchees = mesurer_touchees(autres, corrections, plus_bas)
    print(f"\nOpérations touchées à tort, sur {audit.nombre(len(autres))}")
    print(pd.DataFrame([{
        "seuil": s, "taux (%)": round(100 * taux(au_plus_bas, "trouvee", s), 2),
        "touchées": (touchees["score"] >= s).sum(),
        "dont même catégorie de départ": ((touchees["score"] >= s) & touchees["meme_depart"]).sum(),
    } for s in config.SEUILS_ESSAYES]).to_string(index=False))

    colonnes = ["user_id", "libelle", "categorie_initiale", "categorie_corrigee", "categorie_proposee"]
    erreurs = rejeu[rejeu["comptee"] & (rejeu["categorie_proposee"] != rejeu["categorie_corrigee"])]
    print(f"\n10 erreurs du rejeu, tirées au hasard parmi {len(erreurs)}")
    print(erreurs[colonnes].sample(min(10, len(erreurs)), random_state=config.GRAINE).to_string(index=False))
    print("\nLibellés les plus souvent touchés à tort")
    au_seuil = touchees[touchees["score"] >= config.SEUIL_COMMERCE]
    print(au_seuil.groupby(["libelle", "categorie", "donnee"]).size().nlargest(10).to_string())


if __name__ == "__main__":
    main()
