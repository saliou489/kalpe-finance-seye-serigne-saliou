"""Exploration : calcule les 3 constats pour le client et trace leurs graphiques dans docs/figures/.

Lancement : python -m ml.exploration (après python -m ml.nettoyage)
Seule source des chiffres : le notebook appelle ces fonctions sans refaire les calculs.
"""

import pandas as pd

from ml import config
from ml.audit import nombre, pourcent

MILLION = 1_000_000
BLEU, GRIS, ENCRE = "#257de0", "#b9bec6", "#333333"


# --- Dépenses étudiées ------------------------------------------------------

def charger_propre():
    """Train nettoyé, avec les montants en nombres et le mois de chaque opération."""
    t = pd.read_csv(config.DONNEES_PROPRES / "transactions_train.csv", keep_default_na=False, encoding="utf-8")
    return ajouter_mois(t)


def ajouter_mois(t):
    return t.assign(mois=pd.to_datetime(t["date_heure"]).dt.to_period("M"))


def selectionner_depenses(t, categories):
    """Débits d'une catégorie de type `depense` : l'épargne et les retraits ne sont pas des dépenses."""
    codes = categories.loc[categories["type"] == "depense", "code"]
    return t[(t["sens"] == "debit") & t["categorie"].isin(codes)]


def debits_sans_categorie(t):
    """Débits laissés de côté : sans catégorie, on ne sait pas si c'est une dépense ou de l'épargne."""
    return t[(t["sens"] == "debit") & (t["categorie"] == "")]


# --- Constat 1 : l'argent est éparpillé -------------------------------------

def constat_moyens(depenses):
    """Part de chaque moyen dans les dépenses, et nombre de moyens utilisés par chaque utilisateur."""
    parts = depenses.groupby("source")["montant_fcfa"].sum() / depenses["montant_fcfa"].sum()
    return parts.sort_values(ascending=False), depenses.groupby("user_id")["source"].nunique()


# --- Constat 2 : les fêtes font bondir les dépenses -------------------------

def mois_de_preparation(date):
    """Mois où l'on dépense pour la fête : celui d'avant si elle tombe en début de mois."""
    mois = date.to_period("M")
    return mois - 1 if date.day <= config.FETE_DEBUT_DE_MOIS else mois


def constat_fetes(depenses, calendrier):
    """Une ligne par fête : dépenses du mois de préparation, comparées aux deux mois voisins."""
    totaux = depenses.groupby("mois")["montant_fcfa"].sum()
    lignes = []
    for _, fete in calendrier[calendrier["evenement"].isin(config.FETES)].iterrows():
        mois = mois_de_preparation(pd.Timestamp(fete["date"]))
        # Sans les deux voisins (fête hors de la période), la comparaison est impossible
        if not {mois - 1, mois, mois + 1} <= set(totaux.index):
            continue
        avant, pendant, apres = totaux[mois - 1], totaux[mois], totaux[mois + 1]
        lignes.append({"fete": fete["evenement"], "date": fete["date"], "mois": mois, "avant": avant,
                       "pendant": pendant, "apres": apres, "hausse_avant": pendant / avant - 1,
                       "hausse_voisins": pendant / ((avant + apres) / 2) - 1,
                       # Une fête en début de mois étale ses dépenses sur deux mois
                       "hausse_deux_mois": (pendant + apres) / 2 / avant - 1})
    return pd.DataFrame(lignes)


def hausse_par_categorie(depenses, mois):
    """Hausse de chaque catégorie par rapport à la moyenne des deux mois voisins, en FCFA et en proportion."""
    totaux = depenses.pivot_table(index="categorie", columns="mois", values="montant_fcfa", aggfunc="sum",
                                  fill_value=0)
    voisins = (totaux[mois - 1] + totaux[mois + 1]) / 2
    hausse = pd.DataFrame({"hausse_fcfa": totaux[mois] - voisins, "hausse": totaux[mois] / voisins - 1})
    return hausse.sort_values("hausse_fcfa", ascending=False)


# --- Constat 3 : les plafonds sont souvent dépassés -------------------------

def suivre_plafonds(depenses, budgets):
    """Une ligne par plafond et par mois. Un mois sans dépense compte : le plafond y est respecté."""
    mois = pd.DataFrame({"mois": sorted(depenses["mois"].unique())})
    reel = depenses.groupby(["user_id", "categorie", "mois"], as_index=False)["montant_fcfa"].sum()
    suivi = budgets.merge(mois, how="cross").merge(reel, how="left", on=["user_id", "categorie", "mois"])
    suivi["montant_fcfa"] = suivi["montant_fcfa"].fillna(0)
    return suivi.assign(depasse=suivi["montant_fcfa"] > suivi["plafond_mensuel_fcfa"])


def constat_plafonds(suivi):
    """Part des couples utilisateur et mois avec au moins un dépassement, puis taux de chaque catégorie."""
    au_moins_un = suivi.groupby(["user_id", "mois"])["depasse"].any().mean()
    return au_moins_un, suivi.groupby("categorie")["depasse"].mean().sort_values(ascending=False)


def plafond_sur_depense(suivi):
    """Plafond divisé par la dépense mensuelle moyenne : proche de 1, le plafond est au niveau des habitudes."""
    par_plafond = suivi.groupby(["user_id", "categorie"]).agg(plafond=("plafond_mensuel_fcfa", "first"),
                                                              moyenne=("montant_fcfa", "mean"))
    depense = par_plafond[par_plafond["moyenne"] > 0]
    return depense["plafond"] / depense["moyenne"]


# --- Graphiques -------------------------------------------------------------

def nouvelle_figure(titre, hauteur):
    """Figure vide au style commun."""
    # Importé ici : l'application et les tests des calculs se passent de matplotlib
    from matplotlib.figure import Figure

    figure = Figure(figsize=(9, hauteur), dpi=150, layout="constrained")
    axe = figure.subplots()
    axe.set_title(titre, loc="left", fontsize=12, fontweight="bold", color=ENCRE)
    axe.spines[["top", "right"]].set_visible(False)
    return figure, axe


def barres_horizontales(parts, titre, axe_x, axe_y, decimales=0):
    """Une barre par ligne, la plus grande en haut, valeur écrite au bout."""
    figure, axe = nouvelle_figure(titre, hauteur=1.6 + 0.35 * len(parts))
    barres = axe.barh(parts.index, 100 * parts, color=BLEU, height=0.65)
    axe.bar_label(barres, [pourcent(part, decimales) for part in parts], padding=4, color=ENCRE)
    axe.invert_yaxis()
    axe.set(xlabel=axe_x, ylabel=axe_y)
    return figure


def tracer_moyens(parts, moyens):
    titre = (f"{(moyens == 4).sum()} utilisateurs sur {len(moyens)} paient avec 4 moyens différents ;\n"
             f"{parts.index[0]} seul ne montre que {pourcent(parts.iloc[0], 0)} des dépenses")
    return barres_horizontales(parts, titre, "Part du montant des dépenses (%)", "Moyen de paiement", decimales=1)


def tracer_fetes(depenses, fetes):
    totaux = depenses.groupby("mois")["montant_fcfa"].sum() / MILLION
    noms = fetes.set_index("mois")["fete"]
    pire = fetes.loc[fetes["hausse_voisins"].idxmax()]
    titre = (f"Les dépenses montent les mois de fête : jusqu'à +{pourcent(pire['hausse_voisins'], 0)} "
             f"pour {pire['fete']} {pire['mois'].year}")
    figure, axe = nouvelle_figure(titre, hauteur=4.5)
    axe.bar(range(len(totaux)), totaux, width=0.75, color=[BLEU if m in noms.index else GRIS for m in totaux.index])
    for position, (mois, total) in enumerate(totaux.items()):
        if mois in noms.index:
            axe.annotate(f"{noms[mois].split()[0]}\n{total:.0f}", (position, total), xytext=(0, 3),
                         textcoords="offset points", ha="center", fontsize=9, color=ENCRE)
    axe.set_xticks(range(len(totaux)), [mois.strftime("%m/%y") for mois in totaux.index], rotation=60, fontsize=8)
    axe.set(xlabel="Mois (en bleu : mois où se prépare une fête)", ylabel="Dépenses (millions de FCFA)",
            ylim=(0, 1.12 * totaux.max()))
    return figure


def tracer_plafonds(au_moins_un, taux):
    titre = (f"Au moins un plafond dépassé dans {pourcent(au_moins_un, 0)} des mois,\n"
             f"mais chaque plafond pris seul ne l'est que {pourcent(taux.min(), 0)} à {pourcent(taux.max(), 0)} du temps")
    return barres_horizontales(taux, titre, "Mois où le plafond est dépassé (%)", "Catégorie")


# --- Affichage --------------------------------------------------------------

def main():
    t = charger_propre()
    categories, calendrier, budgets = [pd.read_csv(config.DONNEES / nom, encoding="utf-8") for nom in
                                       ["categories.csv", "calendrier_evenements.csv", "budgets.csv"]]
    depenses, ecartes = selectionner_depenses(t, categories), debits_sans_categorie(t)
    print(f"Dépenses étudiées : {nombre(len(depenses))} lignes, "
          f"{depenses['montant_fcfa'].sum() / MILLION:.1f} millions de FCFA")
    print(f"Débits sans catégorie, non comptés : {nombre(len(ecartes))} lignes, "
          f"{ecartes['montant_fcfa'].sum() / MILLION:.1f} millions de FCFA")

    parts, moyens = constat_moyens(depenses)
    print("\n1. Moyens de paiement\n", parts.map(pourcent).to_string())
    print("Utilisateurs par nombre de moyens :", moyens.value_counts().to_dict())

    fetes = constat_fetes(depenses, calendrier)
    print("\n2. Fêtes (millions de FCFA)")
    print(fetes.assign(**{c: (fetes[c] / MILLION).round(1) for c in ["avant", "pendant", "apres"]},
                       **{c: fetes[c].map(pourcent)
                          for c in ["hausse_avant", "hausse_voisins", "hausse_deux_mois"]})
          .to_string(index=False))
    for fete in fetes.itertuples():
        principales = hausse_par_categorie(depenses, fete.mois).head(4)
        print(f"{fete.fete} {fete.mois} :", ", ".join(
            f"{code} +{ligne.hausse_fcfa / MILLION:.1f} (+{pourcent(ligne.hausse, 0)})"
            for code, ligne in principales.iterrows()))

    suivi = suivre_plafonds(depenses, budgets)
    au_moins_un, taux = constat_plafonds(suivi)
    rapport = plafond_sur_depense(suivi)
    print(f"\n3. Plafonds\nAu moins un dépassement : {pourcent(au_moins_un)} des couples utilisateur et mois")
    print(f"Un plafond donné, un mois donné : {pourcent(suivi['depasse'].mean())}")
    print(f"Plafonds par utilisateur, en moyenne : {len(budgets) / budgets['user_id'].nunique():.1f}")
    print(f"Plafond / dépense moyenne, médiane : {rapport.median():.2f} ; "
          f"plafonds sous la dépense moyenne : {pourcent((rapport < 1).mean())}")
    print(taux.map(pourcent).to_string())

    config.FIGURES.mkdir(parents=True, exist_ok=True)
    tracer_moyens(parts, moyens).savefig(config.FIGURES / "constat_1_moyens.png")
    tracer_fetes(depenses, fetes).savefig(config.FIGURES / "constat_2_fetes.png")
    tracer_plafonds(au_moins_un, taux).savefig(config.FIGURES / "constat_3_plafonds.png")
    print("\nGraphiques écrits dans docs/figures/")


if __name__ == "__main__":
    main()
