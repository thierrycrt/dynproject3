-- Schéma DuckDB du projet dynproject3 (module 2) : tables contrôlées (données propres).
-- Les colonnes suivent EXACTEMENT l'ordre des CSV du module 1 (contrôlé à l'extraction).
-- Les lignes refusées par les contrôles vont dans la table quarantaine, jamais ici.
-- Les clés et CHECK restent un filet de sécurité : une erreur oubliée par les règles bloque le chargement.

-- ======================= RÉFÉRENTIELS =======================
CREATE TABLE fournisseurs (
    code_fournisseur        VARCHAR PRIMARY KEY,
    raison_sociale          VARCHAR NOT NULL,
    type_fournisseur        VARCHAR NOT NULL CHECK (type_fournisseur IN ('LABORATOIRE', 'GROSSISTE')),
    delai_livraison_jours   INTEGER NOT NULL CHECK (delai_livraison_jours > 0)
);

CREATE TABLE pharmacies (
    code_pharmacie          VARCHAR PRIMARY KEY,
    nom                     VARCHAR NOT NULL,
    code_postal             VARCHAR NOT NULL,          -- texte : garde le 0 initial (05000)
    ville                   VARCHAR NOT NULL,
    region                  VARCHAR NOT NULL,
    typologie               VARCHAR NOT NULL,
    taille                  VARCHAR NOT NULL CHECK (taille IN ('petite', 'moyenne', 'grande')),
    surface_m2              INTEGER CHECK (surface_m2 > 0),
    nb_tetes_gondole        INTEGER NOT NULL CHECK (nb_tetes_gondole BETWEEN 1 AND 20),
    nb_vitrines             INTEGER NOT NULL CHECK (nb_vitrines >= 0),
    grossiste_principal     VARCHAR NOT NULL REFERENCES fournisseurs (code_fournisseur),
    est_pharmacie_test      BOOLEAN NOT NULL
);

CREATE TABLE produits (
    code_produit                VARCHAR PRIMARY KEY,
    ean13                       VARCHAR UNIQUE CHECK (ean13 IS NULL OR length(ean13) = 13),   -- peut manquer
    categorie                   VARCHAR NOT NULL,
    taux_tva                    DECIMAL(4, 1) NOT NULL,
    marque                      VARCHAR NOT NULL,
    libelle                     VARCHAR NOT NULL,
    contenance                  VARCHAR,
    prix_achat_ht               DECIMAL(10, 2) NOT NULL CHECK (prix_achat_ht > 0),
    prix_public_conseille_ttc   DECIMAL(10, 2) NOT NULL CHECK (prix_public_conseille_ttc > 0),
    conditionnement             INTEGER NOT NULL CHECK (conditionnement > 0),
    code_laboratoire            VARCHAR NOT NULL REFERENCES fournisseurs (code_fournisseur),
    date_creation               DATE
);

CREATE TABLE assortiment (
    code_pharmacie              VARCHAR NOT NULL REFERENCES pharmacies (code_pharmacie),
    code_produit                VARCHAR NOT NULL REFERENCES produits (code_produit),
    canal                       VARCHAR NOT NULL CHECK (canal IN ('DIRECT_LABO', 'GROSSISTE')),
    code_fournisseur_habituel   VARCHAR NOT NULL REFERENCES fournisseurs (code_fournisseur),
    stock_cible_initial         INTEGER NOT NULL CHECK (stock_cible_initial >= 0),
    PRIMARY KEY (code_pharmacie, code_produit)
);

CREATE TABLE tarifs_vente (
    code_pharmacie      VARCHAR NOT NULL,
    code_produit        VARCHAR NOT NULL,
    date_effet          DATE NOT NULL,
    prix_vente_ttc      DECIMAL(10, 2) NOT NULL CHECK (prix_vente_ttc > 0),
    PRIMARY KEY (code_pharmacie, code_produit, date_effet),
    FOREIGN KEY (code_pharmacie, code_produit) REFERENCES assortiment (code_pharmacie, code_produit)
);

CREATE TABLE emplacements (
    id_emplacement      VARCHAR PRIMARY KEY,
    code_pharmacie      VARCHAR NOT NULL REFERENCES pharmacies (code_pharmacie),
    type_emplacement    VARCHAR NOT NULL CHECK (type_emplacement IN ('TETE_GONDOLE', 'VITRINE')),
    libelle             VARCHAR
);

-- ======================= ACHATS / FOURNISSEURS =======================
CREATE TABLE conditions_commerciales (
    code_fournisseur    VARCHAR NOT NULL REFERENCES fournisseurs (code_fournisseur),
    code_produit        VARCHAR NOT NULL REFERENCES produits (code_produit),
    palier_qte          INTEGER NOT NULL CHECK (palier_qte > 0),
    ug_par_palier       INTEGER NOT NULL CHECK (ug_par_palier > 0),
    date_debut          DATE NOT NULL,
    date_fin            DATE NOT NULL CHECK (date_fin >= date_debut),
    PRIMARY KEY (code_fournisseur, code_produit, date_debut)
);

CREATE TABLE ruptures_fournisseurs (
    id_rupture          VARCHAR PRIMARY KEY,
    code_produit        VARCHAR NOT NULL REFERENCES produits (code_produit),
    code_fournisseur    VARCHAR NOT NULL REFERENCES fournisseurs (code_fournisseur),
    date_debut          DATE NOT NULL,
    date_fin            DATE NOT NULL CHECK (date_fin >= date_debut),
    motif               VARCHAR
);

CREATE TABLE commandes_entetes (
    num_commande            VARCHAR PRIMARY KEY,
    code_pharmacie          VARCHAR NOT NULL REFERENCES pharmacies (code_pharmacie),
    code_fournisseur        VARCHAR NOT NULL REFERENCES fournisseurs (code_fournisseur),
    date_commande           DATE NOT NULL,
    date_livraison_prevue   DATE NOT NULL CHECK (date_livraison_prevue > date_commande),
    nb_lignes               INTEGER NOT NULL CHECK (nb_lignes > 0),
    montant_ht              DECIMAL(12, 2) NOT NULL
);

CREATE TABLE commandes_lignes (
    num_commande    VARCHAR NOT NULL REFERENCES commandes_entetes (num_commande),
    num_ligne       INTEGER NOT NULL,
    code_produit    VARCHAR NOT NULL REFERENCES produits (code_produit),
    qte_commandee   INTEGER NOT NULL CHECK (qte_commandee > 0),
    qte_ug_prevue   INTEGER NOT NULL CHECK (qte_ug_prevue >= 0),
    prix_achat_ht   DECIMAL(10, 2) NOT NULL,
    montant_ht      DECIMAL(12, 2) NOT NULL,
    date_commande   DATE NOT NULL,
    PRIMARY KEY (num_commande, num_ligne)
);

CREATE TABLE receptions_entetes (
    num_reception       VARCHAR PRIMARY KEY,
    code_pharmacie      VARCHAR NOT NULL REFERENCES pharmacies (code_pharmacie),
    code_fournisseur    VARCHAR NOT NULL REFERENCES fournisseurs (code_fournisseur),
    num_commande        VARCHAR REFERENCES commandes_entetes (num_commande),   -- NULL pour une dotation gratuite
    date_reception      DATE NOT NULL,
    type_reception      VARCHAR NOT NULL CHECK (type_reception IN ('COMMANDE', 'DOTATION_GRATUITE')),
    CHECK ((type_reception = 'COMMANDE') = (num_commande IS NOT NULL))
);

CREATE TABLE receptions_lignes (
    num_reception   VARCHAR NOT NULL REFERENCES receptions_entetes (num_reception),
    num_ligne       INTEGER NOT NULL,
    num_commande    VARCHAR,
    code_produit    VARCHAR NOT NULL REFERENCES produits (code_produit),
    qte_commandee   INTEGER NOT NULL CHECK (qte_commandee >= 0),
    qte_recue       INTEGER NOT NULL CHECK (qte_recue >= 0 AND qte_recue <= qte_commandee),
    qte_ug          INTEGER NOT NULL CHECK (qte_ug >= 0),
    motif_ecart     VARCHAR CHECK (motif_ecart IS NULL OR motif_ecart IN ('RUPTURE_FOURNISSEUR', 'LIVRAISON_PARTIELLE')),
    date_reception  DATE NOT NULL,
    PRIMARY KEY (num_reception, num_ligne),
    FOREIGN KEY (num_commande, num_ligne) REFERENCES commandes_lignes (num_commande, num_ligne)
);

-- ======================= MARKETING =======================
CREATE TABLE campagnes (
    id_campagne     VARCHAR PRIMARY KEY,
    libelle         VARCHAR NOT NULL,
    marque          VARCHAR NOT NULL,
    categorie       VARCHAR NOT NULL,
    date_debut      DATE NOT NULL,
    date_fin        DATE NOT NULL CHECK (date_fin >= date_debut),
    nb_semaines     INTEGER NOT NULL,
    produits        VARCHAR NOT NULL        -- codes produits séparés par des virgules
);

CREATE TABLE diffusions (
    id_diffusion        VARCHAR PRIMARY KEY,
    code_pharmacie      VARCHAR NOT NULL,
    id_emplacement      VARCHAR NOT NULL REFERENCES emplacements (id_emplacement),
    type_emplacement    VARCHAR NOT NULL CHECK (type_emplacement IN ('TETE_GONDOLE', 'VITRINE')),
    code_produit        VARCHAR NOT NULL,
    date_debut          DATE NOT NULL,
    date_fin            DATE NOT NULL CHECK (date_fin >= date_debut),
    nb_semaines         INTEGER NOT NULL,
    id_campagne         VARCHAR REFERENCES campagnes (id_campagne),
    FOREIGN KEY (code_pharmacie, code_produit) REFERENCES assortiment (code_pharmacie, code_produit)
);

-- ======================= VENTES =======================
CREATE TABLE ventes_entetes (
    id_ticket       VARCHAR PRIMARY KEY,
    code_pharmacie  VARCHAR NOT NULL REFERENCES pharmacies (code_pharmacie),
    date_vente      DATE NOT NULL,
    heure_vente     TIME NOT NULL,
    nb_lignes       INTEGER NOT NULL CHECK (nb_lignes > 0),
    nb_articles     INTEGER NOT NULL CHECK (nb_articles >= nb_lignes),
    montant_ttc     DECIMAL(12, 2) NOT NULL CHECK (montant_ttc >= 0),
    remise_ttc      DECIMAL(12, 2) NOT NULL CHECK (remise_ttc >= 0),
    mode_paiement   VARCHAR NOT NULL
);

CREATE TABLE ventes_lignes (
    id_ticket           VARCHAR NOT NULL REFERENCES ventes_entetes (id_ticket),
    num_ligne           INTEGER NOT NULL,
    code_produit        VARCHAR NOT NULL REFERENCES produits (code_produit),
    quantite            INTEGER NOT NULL CHECK (quantite > 0),
    prix_unitaire_ttc   DECIMAL(10, 2) NOT NULL CHECK (prix_unitaire_ttc > 0),
    remise_ttc          DECIMAL(10, 2) NOT NULL CHECK (remise_ttc >= 0),
    montant_ttc         DECIMAL(12, 2) NOT NULL,
    date_vente          DATE NOT NULL,
    PRIMARY KEY (id_ticket, num_ligne)
);

-- ======================= STOCK =======================
CREATE TABLE inventaires (
    date_inventaire     DATE NOT NULL,
    code_pharmacie      VARCHAR NOT NULL,
    code_produit        VARCHAR NOT NULL,
    stock               INTEGER NOT NULL CHECK (stock >= 0),
    PRIMARY KEY (code_pharmacie, code_produit, date_inventaire),
    FOREIGN KEY (code_pharmacie, code_produit) REFERENCES assortiment (code_pharmacie, code_produit)
);

CREATE TABLE mouvements_stock (
    date_mouvement      DATE NOT NULL,
    code_pharmacie      VARCHAR NOT NULL,
    code_produit        VARCHAR NOT NULL,
    type_mouvement      VARCHAR NOT NULL CHECK (type_mouvement IN
                            ('RECEPTION', 'UNITES_GRATUITES', 'DOTATION_GRATUITE', 'VENTE', 'DEMARQUE')),
    quantite            INTEGER NOT NULL CHECK (quantite <> 0),
    reference           VARCHAR,
    CHECK ((type_mouvement IN ('VENTE', 'DEMARQUE')) = (quantite < 0)),
    FOREIGN KEY (code_pharmacie, code_produit) REFERENCES assortiment (code_pharmacie, code_produit)
);

-- ======================= VÉRITÉ TERRAIN (évaluation uniquement) =======================
CREATE SCHEMA verite;

CREATE TABLE verite.uplift_diffusions (
    id_diffusion                    VARCHAR PRIMARY KEY,
    uplift_reel                     DOUBLE NOT NULL,
    demande_base_attendue           DOUBLE,
    demande_incrementale_attendue   DOUBLE,
    effet_report_apres              DOUBLE,
    ventes_pendant                  INTEGER,
    ventes_perdues_pendant          INTEGER
);

CREATE TABLE verite.ventes_perdues_mensuelles (
    mois                VARCHAR NOT NULL,
    code_pharmacie      VARCHAR NOT NULL,
    code_produit        VARCHAR NOT NULL,
    demande_non_servie  INTEGER NOT NULL CHECK (demande_non_servie > 0),
    PRIMARY KEY (code_pharmacie, code_produit, mois)
);

CREATE TABLE verite.anomalies_injectees (
    table_source    VARCHAR NOT NULL,
    fichier         VARCHAR NOT NULL,
    cle_metier      VARCHAR NOT NULL,
    type_anomalie   VARCHAR NOT NULL,
    regle_attendue  VARCHAR NOT NULL,
    famille         VARCHAR NOT NULL
);

-- ======================= QUALITÉ =======================
-- Toute ligne refusée est conservée ici avec la raison du refus. Rien n'est jeté.
CREATE TABLE quarantaine (
    table_source    VARCHAR NOT NULL,
    fichier         VARCHAR NOT NULL,
    ligne           INTEGER NOT NULL,           -- numéro de ligne dans le fichier (l'en-tête est la ligne 1)
    cle_metier      VARCHAR,
    famille         VARCHAR NOT NULL CHECK (famille IN ('STRUCTURE', 'TECHNIQUE', 'DOUBLON', 'METIER', 'REFERENCE')),
    code_regle      VARCHAR NOT NULL,
    motif           VARCHAR NOT NULL,
    contenu_brut    VARCHAR NOT NULL,           -- la ligne telle qu'elle était dans le fichier
    controle_le     TIMESTAMP NOT NULL,
    PRIMARY KEY (table_source, fichier, ligne)
);

-- Valeurs corrigées sans rejet (espaces, accents, casse, variantes d'écriture).
CREATE TABLE journal_corrections (
    table_source        VARCHAR NOT NULL,
    fichier             VARCHAR NOT NULL,
    ligne               INTEGER NOT NULL,
    cle_metier          VARCHAR,
    colonne             VARCHAR NOT NULL,
    valeur_brute        VARCHAR,
    valeur_corrigee     VARCHAR,
    type_correction     VARCHAR NOT NULL
);

-- Fichiers sources : empreinte SHA-256 pour prouver que la copie brute est fidèle.
CREATE TABLE sources (
    fichier             VARCHAR PRIMARY KEY,
    table_source        VARCHAR NOT NULL,
    nb_lignes           BIGINT NOT NULL,
    taille_octets       BIGINT NOT NULL,
    empreinte_sha256    VARCHAR NOT NULL,
    extrait_le          TIMESTAMP NOT NULL
);
