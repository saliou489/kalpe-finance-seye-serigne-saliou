"""Compare les méthodes de prévision et prévoit juillet 2026 (EF7).

Lancement : python -m ml.prevoir (après python -m ml.nettoyage), environ 30 secondes.
Écrit docs/evaluation_prevision.md, predictions/budget_juillet_2026.csv et modeles/effets_mois.csv.
"""

import joblib
import pandas as pd

from ml import audit, categorisation, config, exploration, prevision
from ml.audit import nombre, pourcent
from ml.nettoyage import FACTEUR_ERREUR

SORTIE = config.PREDICTIONS / "budget_juillet_2026.csv"
NOMS_MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
             "novembre", "décembre"]
MOYENNE, MEDIANE = "Moyenne des 3 derniers mois", "Médiane de tout l'historique"


# --- Dépenses ---------------------------------------------------------------

def classer_manquantes(t, modele):
    """D-07 : le modèle classe les lignes sans catégorie qui ont un libellé. `reclassee` les signale."""
    lignes = (t["categorie"] == "") & (t["libelle"] != "")
    if not lignes.any():
        return t.assign(reclassee=False)
    predites, _ = categorisation.predire(modele, t.loc[lignes, categorisation.COLONNES])
    return t.assign(categorie=t["categorie"].mask(lignes, pd.Series(predites, index=t.index[lignes])), reclassee=lignes)


def corriger_reclassees(t):
    """D-06, repassée sur les lignes reclassées seulement : les autres l'ont déjà été au nettoyage."""
    extremes = t.index.isin(audit.montants_extremes(t).index) & t["reclassee"]
    return t.assign(montant_fcfa=t["montant_fcfa"].mask(extremes, t["montant_fcfa"] // FACTEUR_ERREUR))


def remettre_montants_aberrants(t):
    """Annule D-06, pour mesurer ce que ces montants font à la prévision."""
    return t.assign(montant_fcfa=pd.to_numeric(t["montant_origine"]).abs())


def tables(t, categories, modele_csv):
    """Table des dépenses, et la même avec les montants aberrants. Ordre des lignes : celui du fichier à rendre."""
    lignes = pd.MultiIndex.from_frame(modele_csv[["user_id", "categorie"]])
    mois = pd.period_range(config.DATE_DEBUT, config.DATE_FIN, freq="M")
    return [prevision.construire_table(exploration.selectionner_depenses(x, categories), lignes, mois)
            for x in (t, remettre_montants_aberrants(t))]


def preparer():
    """Transactions prêtes et leurs deux tables. Sert aussi au notebook."""
    modele_csv = pd.read_csv(config.DONNEES / "modele_soumission_budget.csv", encoding="utf-8")
    categories = pd.read_csv(config.DONNEES / "categories.csv", encoding="utf-8")
    t = corriger_reclassees(classer_manquantes(exploration.charger_propre(), joblib.load(config.MODELE)))
    return t, *tables(t, categories, modele_csv)


# --- Mesures ----------------------------------------------------------------

def mesurer(table, mois, mesure=prevision.wape, passe=None):
    """Une ligne par mois, une colonne par méthode. `passe` remplace l'historique, jamais les dépenses réelles."""
    passe = table if passe is None else passe
    return pd.DataFrame({nom: {m: mesure(table[m], prevision.prevoir_mois(passe, m, methode)) for m in mois}
                         for nom, methode in prevision.METHODES.items()})


def mesurer_categories(table, mois):
    """Par catégorie, sur les mois donnés réunis."""
    prevu = pd.concat({m: prevision.prevoir_mois(table, m) for m in mois}, axis=1)
    reel, par = table[mois], lambda x: x.groupby(level="categorie").sum().sum(axis=1)
    return pd.DataFrame({"wape": par((reel - prevu).abs()) / par(reel), "part": par(reel) / reel.sum().sum(),
                         "zeros": (reel == 0).groupby(level="categorie").mean().mean(axis=1),
                         "biais": par(prevu) / par(reel) - 1}).sort_values("wape")


def mois_de_fete(calendrier):
    """Mois où se prépare chaque fête, comme au constat 2 : {mois: fête}."""
    fetes = calendrier[calendrier["evenement"].isin(config.FETES)]
    return {exploration.mois_de_preparation(pd.Timestamp(f.date)): f.evenement for f in fetes.itertuples()}


def essayer_magal(table, mois, fetes):
    """D-12 : que coûte la hausse du Magal, ajoutée à tort à un mois ordinaire, ou oubliée en août 2025 ?

    Hausse mesurée en août 2024, avant tous les mois évalués, de deux façons.
    """
    totaux = table.groupby(level="categorie").sum()
    juillet, aout, septembre = [totaux[pd.Period(f"2024-{m}", "M")] for m in ("07", "08", "09")]
    ordinaires, magal = [m for m in mois if m not in fetes], pd.Period("2025-08", "M")
    lignes = []
    for nom, hausse in [("août rapporté à juillet", aout / juillet),
                        ("août rapporté à la moyenne de juillet et septembre", 2 * aout / (juillet + septembre))]:
        facteur = hausse.loc[table.index.get_level_values("categorie")].to_numpy()
        lignes.append({
            "hausse": nom,
            "ordinaires": pd.Series([prevision.wape(table[m], prevision.prevoir_mois(table, m)) for m in ordinaires]).mean(),
            "ajoutee": pd.Series([prevision.wape(table[m], facteur * prevision.prevoir_mois(table, m))
                                  for m in ordinaires]).mean(),
            "magal": prevision.wape(table[magal], prevision.prevoir_mois(table, magal)),
            "oubliee": prevision.wape(table[magal], prevision.prevoir_mois(table, magal) / facteur)})
    return lignes


def mesurer_historiques_courts(table, mois):
    """Comme dans l'application : quelques mois seulement, et les effets moyens de chaque mois de l'année."""
    def essayer(m, longueur):
        passe = prevision.avant(table, m)
        annee = prevision.effets_moyens(prevision.effets_de_mois(passe))
        return prevision.wape(table[m], prevision.prevoir_avec_calendrier(passe.iloc[:, -longueur:], annee, m))

    return {n: pd.Series([essayer(m, n) for m in mois]).mean() for n in config.HISTORIQUES_ESSAYES}


# --- Rapport ----------------------------------------------------------------

def en_lettres(mois):
    return f"{NOMS_MOIS[mois.month - 1]} {mois.year}"


def decimal(valeur):
    return f"{valeur:.3f}".replace(".", ",")


def signe(part):
    return f"{100 * part:+.1f} %".replace(".", ",")


def ecart(valeur):
    return f"{round(valeur, 3) + 0:+.3f}".replace(".", ",")  # + 0 : jamais « -0,000 »


def millions(montant):
    return f"{montant / exploration.MILLION:.1f}".replace(".", ",")


def tableau(entetes, lignes):
    return ["| " + " | ".join(entetes) + " |", "|" + "---|" * len(entetes),
            *("| " + " | ".join(ligne) + " |" for ligne in lignes), ""]


def ecrire_methodes(wapes):
    """Une ligne par méthode, une colonne par mois, puis la moyenne."""
    return tableau(["Méthode", *map(en_lettres, wapes.index), "**Moyenne**"],
                   [[nom, *map(decimal, serie), f"**{decimal(serie.mean())}**"] for nom, serie in wapes.items()])


def ecrire_fetes(wapes, tous_biais, fetes):
    est_fete = wapes.index.isin(list(fetes))
    lignes = [[f"{en_lettres(m)} ({fetes[m]})", decimal(wapes.loc[m, MEDIANE]), decimal(wapes.loc[m, prevision.RETENUE]),
               signe(tous_biais.loc[m, prevision.RETENUE])] for m in wapes.index[est_fete]]
    for nom, choix in [("Moyenne des mois de fête", est_fete), ("Moyenne des autres mois", ~est_fete)]:
        lignes.append([nom, decimal(wapes.loc[choix, MEDIANE].mean()), decimal(wapes.loc[choix, prevision.RETENUE].mean()),
                       signe(tous_biais.loc[choix, prevision.RETENUE].mean())])
    return tableau(["Mois prévu", "WAPE, médiane", "WAPE, retenue", "Total prévu face au réel, retenue"], lignes)


def ecrire_totaux(table, mois):
    totaux = prevision.totaux_par_utilisateur(table)
    lignes = [[en_lettres(m), signe(prevision.biais(table[m], prevision.prevoir_mois(table, m))),
               signe(prevision.biais(totaux[m], prevision.prevoir_mois(totaux, m)))] for m in mois]
    return tableau(["Mois prévu", "Somme des 12 catégories", "Total prévu à part"], lignes)


def wape_moyen(table, facteur=1):
    """Méthode retenue sur les derniers mois, toutes les prévisions multipliées par `facteur`."""
    mois = table.columns[-config.MOIS_COMPARES:]
    return pd.Series([prevision.wape(table[m], facteur * prevision.prevoir_mois(table, m)) for m in mois]).mean()


def ecrire_juillet(table, juillet):
    precedent = juillet - 12
    reel, prevu = table[precedent].sum(), prevision.prevoir_mois(table, juillet).sum()
    totaux = prevision.totaux_par_utilisateur(table)
    a_part = prevision.prevoir_mois(totaux, juillet).sum()
    refait = prevision.biais(table[precedent], prevision.prevoir_mois(table, precedent))
    return [
        f"- Prévu pour {en_lettres(juillet)}, somme des 6 240 valeurs : **{millions(prevu)} millions de FCFA**. "
        f"Réel de {en_lettres(precedent)} : {millions(reel)} millions. Écart : {signe(prevu / reel - 1)}.",
        "- L'écart vient de la méthode, pas d'une baisse attendue des dépenses : la médiane compte 0 pour une dépense "
        f"rare et ignore les mois exceptionnels. Appliquée à {en_lettres(precedent)} avec le seul passé, elle donnait déjà {signe(refait)}.",
        f"- Le total prévu à part (D-26) est de {millions(a_part)} millions, soit {signe(a_part / reel - 1)} face à "
        f"{en_lettres(precedent)}.",
        "- La somme basse est voulue dans le fichier noté : le WAPE additionne des écarts absolus, et la médiane est la "
        f"valeur qui les réduit. Relever toutes les prévisions de 10 % rapprocherait le total, mais le WAPE moyen des "
        f"{config.MOIS_COMPARES} mois passerait de {decimal(wape_moyen(table))} à {decimal(wape_moyen(table, 1.1))}.",
        ""]


def ecrire_rapport(t, table, aberrante):
    mois = table.columns[-config.MOIS_DETAILLES:]
    trois, juillet = mois[-config.MOIS_COMPARES:], table.columns[-1] + 1
    calendrier = pd.read_csv(config.DONNEES / "calendrier_evenements.csv", encoding="utf-8")
    fetes = mois_de_fete(calendrier)
    wapes, tous_biais = mesurer(table, mois), mesurer(table, mois, prevision.biais)
    avec_aberrants = mesurer(table, trois, passe=aberrante)
    a_part = exploration.debits_sans_categorie(t)
    remis = pd.to_numeric(t["montant_origine"]).abs() != t["montant_fcfa"]
    propres, sales = wapes.loc[trois].mean(), avec_aberrants.mean()
    return "\n".join([
        "# Évaluation de la prévision",
        "",
        "> Fichier généré par `python -m ml.prevoir` : ne pas le modifier à la main.",
        "",
        "## Données et règle du jeu",
        "",
        f"- Table de {nombre(len(table))} lignes (520 utilisateurs x 12 catégories) et {len(table.columns)} mois, zéros "
        f"compris : {pourcent((table == 0).to_numpy().mean())} des cases valent 0.",
        f"- D-07 : {nombre(t['reclassee'].sum())} lignes sans catégorie ont été classées par le modèle. La règle des "
        f"montants 100 fois trop grands, repassée sur elles, en a corrigé {(remis & t['reclassee']).sum()}.",
        f"- Laissés à part, faute de libellé et de catégorie : {len(a_part)} débits, {nombre(a_part['montant_fcfa'].sum())} "
        "FCFA en tout.",
        "- **Jamais le futur** : pour prévoir un mois, une méthode ne reçoit que les mois d'avant ; les effets de mois sont "
        "recalculés à chaque fois. Limite : le nettoyage et le modèle de catégorisation, eux, ont vu les 24 mois. Ils "
        "servent à lire les opérations passées, pas à prévoir.",
        "- WAPE : somme des écarts divisée par la somme des dépenses. Seuil pour tous les points : "
        "0,56 ; points partiels : 0,61.",
        "",
        "## Les quatre méthodes sur trois mois passés",
        "",
        *ecrire_methodes(wapes.loc[trois]),
        f"## Est-ce stable ? Les mêmes méthodes sur {config.MOIS_DETAILLES} mois",
        "",
        *tableau(["Mois prévu", *prevision.METHODES],
                 [[en_lettres(m), *map(decimal, ligne)] for m, ligne in wapes.iterrows()]
                 + [["**Moyenne**", *(f"**{decimal(v)}**" for v in wapes.mean())]]),
        f"La méthode retenue fait mieux que la médiane simple {(wapes[prevision.RETENUE] < wapes[MEDIANE]).sum()} mois sur "
        f"{len(wapes)}.",
        "",
        "## Effet des fêtes",
        "",
        *ecrire_fetes(wapes, tous_biais, fetes),
        "- L'effet du mois sert surtout ces mois-là : c'est là que la méthode retenue s'écarte le plus de la médiane simple. "
        "La Korité et le Magal sont tombés le même mois en 2025 et en 2026, ou en 2024 et en 2025 : ils sont donc attendus.",
        "- Les fêtes musulmanes avancent d'environ 11 jours par an, et la méthode regarde le même mois de l'année. La "
        "Tabaski du 7 juin 2025 a gonflé mai **et** juin 2025. Celle du 27 mai 2026 ne pèse que sur mai : la prévision de "
        f"mai 2026 est trop basse ({signe(tous_biais.loc[trois[1], prevision.RETENUE])}), et celle de juin 2026 rajoute une "
        f"fête qui n'y est plus (WAPE {decimal(wapes.loc[trois[2], prevision.RETENUE])}, contre "
        f"{decimal(wapes.loc[trois[2], MEDIANE])} pour la médiane simple).",
        "",
        "### Faut-il ajouter le Magal du 2 août 2026 à juillet ? (D-12 : non)",
        "",
        "Hausse mesurée en août 2024, seul Magal connu avant tous les mois évalués.",
        "",
        *tableau(["Hausse", "Mois sans fête", "Hausse ajoutée à tort", "Août 2025 (Magal)", "Hausse oubliée à tort"],
                 [[e["hausse"], *(decimal(e[c]) for c in ("ordinaires", "ajoutee", "magal", "oubliee"))]
                  for e in essayer_magal(table, mois, fetes)]),
        "Le résultat dépend de la façon de mesurer la hausse : par rapport à juillet, elle contient aussi ce qui distingue "
        "un mois d'août ordinaire. Août n'a pas d'exemple sans Magal dans les données : on ne peut pas séparer les deux.",
        "",
        "## Effet des montants aberrants",
        "",
        f"Les {nombre(remis.sum())} montants divisés par 100 au nettoyage (D-06) sont remis dans l'historique. Les dépenses "
        f"à prévoir restent les vraies. WAPE moyen des {config.MOIS_COMPARES} mois.",
        "",
        *tableau(["Méthode", "Montants corrigés", "Montants aberrants remis", "Écart"],
                 [[nom, decimal(propres[nom]), decimal(sales[nom]), ecart(sales[nom] - propres[nom])]
                  for nom in prevision.METHODES]),
        "Une moyenne répartit un montant 100 fois trop grand sur tous les mois prévus. La médiane ne regarde que le rang des "
        "mois : un mois énorme y compte comme un mois un peu cher. La méthode retenue y est un peu plus sensible, car les "
        "effets de mois viennent de totaux.",
        "",
        f"## WAPE par catégorie (méthode retenue, {config.MOIS_COMPARES} mois réunis)",
        "",
        *tableau(["Catégorie", "WAPE", "Part des dépenses", "Mois sans aucune dépense", "Total prévu face au réel"],
                 [[code, decimal(c.wape), pourcent(c.part), pourcent(c.zeros), signe(c.biais)]
                  for code, c in mesurer_categories(table, trois).iterrows()]),
        "- Un WAPE proche de 1 veut dire que prévoir 0 ferait aussi bien : la catégorie est **presque imprévisible**. C'est "
        "le cas des dépenses absentes environ un mois sur deux ou plus : on sait qu'elles arriveront, pas quand.",
        "- LOGEM est l'exception : beaucoup de zéros aussi, mais presque tous chez les hébergés. Les locataires paient à peu "
        "près le même loyer chaque mois.",
        "",
        "## Pourquoi prévoir le total à part (D-26)",
        "",
        *ecrire_totaux(table, trois),
        "La différence s'affiche en « Imprévus » dans l'application.",
        "",
        f"## {en_lettres(juillet).capitalize()} face à {en_lettres(juillet - 12)}",
        "",
        *ecrire_juillet(table, juillet),
        "## Avec un historique court, comme dans l'application",
        "",
        f"Mêmes utilisateurs, {config.MOIS_DETAILLES} mois évalués, mais on ne garde que les derniers mois de chacun. Les "
        "effets viennent du calendrier moyen, comme `modeles/effets_mois.csv`.",
        "",
        *tableau(["Historique", "WAPE moyen"],
                 [[f"{n} mois", decimal(v)] for n, v in mesurer_historiques_courts(table, mois).items()]
                 + [["tout, effets de chaque mois (méthode notée)", decimal(wapes[prevision.RETENUE].mean())]]),
    ])


def main():
    t, table, aberrante = preparer()
    juillet = table.columns[-1] + 1
    prevu = prevision.en_francs(prevision.prevoir_mois(table, juillet))
    prevu.rename("montant_prevu").reset_index().to_csv(SORTIE, index=False, encoding="utf-8", lineterminator="\n")

    totaux = prevision.totaux_par_utilisateur(table)
    effets = pd.concat([prevision.effets_moyens(prevision.effets_de_mois(x)) for x in (table, totaux)])
    effets.round(4).to_csv(config.EFFETS_MOIS, encoding="utf-8", lineterminator="\n")

    (config.DOCS / "evaluation_prevision.md").write_text(ecrire_rapport(t, table, aberrante), encoding="utf-8",
                                                          newline="\n")
    print(f"{nombre(len(prevu))} valeurs pour {en_lettres(juillet)} : {SORTIE.relative_to(config.RACINE)}")
    print(f"Écrits aussi : {config.EFFETS_MOIS.relative_to(config.RACINE)} et docs/evaluation_prevision.md")


if __name__ == "__main__":
    main()
