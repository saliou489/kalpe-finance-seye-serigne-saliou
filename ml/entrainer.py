"""Entraîne le modèle sur toutes les lignes utilisables, l'enregistre et écrit predictions/categories_test.csv.

Lancement : python -m ml.entrainer (après python -m ml.nettoyage)
Graine fixée : deux exécutions donnent le même CSV.
Le modèle est versionné une seule fois (D-18) : ne pas le remplacer sans décision, il pèse 22 Mo dans l'historique.
"""

import joblib
import pandas as pd

from ml import audit, categorisation, config


def charger_apprentissage():
    """Lignes du train nettoyé qui ont une catégorie et un libellé."""
    t = pd.read_csv(config.DONNEES_PROPRES / "transactions_train.csv", keep_default_na=False, encoding="utf-8")
    return t[t["apprentissage"]]


def charger_test():
    """Le test n'a besoin d'aucun nettoyage (docs/audit_anomalies.md) : seul le montant devient un nombre."""
    t = audit.charger("transactions_test.csv")
    return t.assign(montant_fcfa=pd.to_numeric(t["montant_fcfa"]))


def comparer_repartitions(train, test):
    """Part de chaque catégorie, en % : un grand écart signalerait un modèle qui se trompe en bloc."""
    parts = pd.DataFrame({"train": train.value_counts(normalize=True), "test": test.value_counts(normalize=True)})
    parts = (100 * parts.fillna(0)).sort_values("train", ascending=False)
    return parts.assign(ecart=parts["test"] - parts["train"], rapport=parts["test"] / parts["train"])


def main():
    train, test = charger_apprentissage(), charger_test()
    # n_jobs : une catégorie par cœur du processeur, sans changer le résultat
    modele = categorisation.creer_modele().set_params(classifieur__n_jobs=-1)
    modele.fit(train[categorisation.COLONNES], train["categorie"])

    config.MODELE.parent.mkdir(exist_ok=True)
    joblib.dump(modele, config.MODELE, compress=3)
    print(f"Modèle appris sur {audit.nombre(len(train))} lignes : {config.MODELE.relative_to(config.RACINE)}, "
          f"{config.MODELE.stat().st_size / 1e6:.1f} Mo")

    predites, scores = categorisation.predire(modele, test[categorisation.COLONNES])
    sortie = config.PREDICTIONS / "categories_test.csv"
    pd.DataFrame({"transaction_id": test["transaction_id"], "categorie_predite": predites}).to_csv(
        sortie, index=False, encoding="utf-8", lineterminator="\n")
    print(f"{audit.nombre(len(test))} prédictions : {sortie.relative_to(config.RACINE)}, "
          f"score de confiance moyen {scores.mean():.3f}")
    print("\nPart de chaque catégorie (%)\n",
          comparer_repartitions(train["categorie"], pd.Series(predites)).round(2).to_string())


if __name__ == "__main__":
    main()
