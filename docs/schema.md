# Schéma de la base

```mermaid
erDiagram
    UTILISATEUR ||--o{ IMPORT : lance
    UTILISATEUR ||--o{ TRANSACTION : possede
    UTILISATEUR ||--o{ CORRECTION : fait
    UTILISATEUR ||--o{ PLAFOND : fixe
    IMPORT |o--o{ TRANSACTION : apporte
    IMPORT ||--o{ LIGNE_REJETEE : signale
    CATEGORIE |o--o{ TRANSACTION : classe
    CATEGORIE ||--o{ PLAFOND : limite
    CATEGORIE ||--o{ CORRECTION : "initiale et corrigee"
    TRANSACTION ||--o{ CORRECTION : recoit

    UTILISATEUR {
        bigint id PK
        varchar username UK
        varchar password "haché"
    }
    CATEGORIE {
        varchar code PK
        varchar libelle
        varchar type "depense, neutre, revenu"
    }
    IMPORT {
        bigint id PK
        bigint utilisateur_id FK
        varchar source
        varchar nom_fichier
        timestamptz date_import
        int nb_ajoutees
        int nb_doublons
        int nb_rejetees
    }
    LIGNE_REJETEE {
        bigint id PK
        bigint import_releve_id FK
        int numero_ligne
        text contenu
        varchar motif
    }
    TRANSACTION {
        bigint id PK
        bigint utilisateur_id FK
        bigint import_releve_id FK "facultatif"
        varchar source
        varchar reference_origine "vide pour la banque"
        varchar cle_doublon "identifiant, ou clé calculée pour la banque"
        timestamptz date_heure
        varchar libelle
        varchar libelle_normalise
        varchar type_operation "facultatif"
        int montant_fcfa "supérieur à 0"
        varchar sens "debit, credit"
        varchar categorie_id FK "vide si non classée"
        float score_confiance "vide, ou de 0 à 1"
        varchar origine_categorie "modele, correction, regle"
    }
    CORRECTION {
        bigint id PK
        bigint utilisateur_id FK
        bigint transaction_id FK
        varchar libelle_normalise
        varchar categorie_initiale_id FK "vide si non classée"
        varchar categorie_corrigee_id FK
        timestamptz date_correction
        bool retenue "faux si remplacée ou oubliée"
    }
    PLAFOND {
        bigint id PK
        bigint utilisateur_id FK
        varchar categorie_id FK
        int plafond_mensuel_fcfa "supérieur à 0"
    }
```

- **Propriétaire** : chaque import, transaction, correction et plafond porte son utilisateur ; une ligne rejetée appartient à celui de son import.
- **Unicité** : une transaction par (utilisateur, source, `cle_doublon`), un plafond par (utilisateur, catégorie).
- **Préférences** : les corrections `retenue` s'appliquent aux opérations suivantes. Les autres restent, sans effet : elles signalent une opération corrigée à la main, que l'application ne propose plus de changer.
- **Clé de doublon** (D-13) : l'identifiant du relevé pour Wave et Orange Money ; date, sens, montant, rang et libellé pour la banque.
- **Index** : (utilisateur, date) sur les transactions et les imports ; (utilisateur, libellé normalisé) sur les corrections.
- **Suppression** : une catégorie utilisée ne peut pas être supprimée ; effacer un import garde ses transactions, effacer un utilisateur efface ses données.
- **Banque** : son relevé n'a ni référence ni heure. La référence reste vide, et la page n'affiche que le jour.
