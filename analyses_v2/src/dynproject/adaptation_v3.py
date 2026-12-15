"""Adaptation V3 -> V2 : présente les données de la V3 avec les tables et colonnes de la V2.

Les analyses V2 (produit, emplacement, parc, prévision, rupture) n'ont pas changé.
Seule la lecture change : au lieu de la base SQLite de la V2, on lit
  - l'entrepôt de la phase 2 (data/entrepot/etoile/*.parquet) ;
  - quelques tables propres de la phase 1 (data/controle/propre/*.csv) : assortiment, tarifs,
    stock initial, dotations.

Différences avec la V2, à connaître :
  - le stock de chaque semaine est recalculé : stock initial + entrées - ventes - démarque ;
  - les ventes perdues viennent des manquants notés au comptoir (fait_manquants) :
    demande = ventes + manquants, et une semaine « en rupture » a au moins un manquant (comme en V2) ;
  - les lignes de commande d'un même produit, la même semaine, sont regroupées en une seule commande
    (la V2 n'en avait qu'une par semaine) ;
  - seules les semaines complètes (du lundi au samedi) sont gardées.

Sécurité : les dossiers sont seulement lus ; le code pharmacie est vérifié puis passé en paramètre SQL.
"""
import re
from pathlib import Path

import duckdb
import pandas as pd

# Un code pharmacie V3 : PH suivi de 4 chiffres (PH0000 = pharmacie test).
FORMAT_CODE_PHARMACIE = re.compile(r"^PH\d{4}$")

# Libellés V2 des types d'emplacement.
TYPES_EMPLACEMENT = {"TETE_DE_GONDOLE": "Tête de gondole", "VITRINE": "Vitrine"}

# Tables de l'entrepôt (phase 2) et de la phase 1 utilisées ici.
TABLES_ENTREPOT = ["dim_pharmacie", "dim_produit", "dim_fournisseur", "dim_emplacement",
                   "fait_lignes_ventes", "fait_achats", "fait_demarque", "fait_diffusions", "fait_manquants"]
TABLES_CONTROLE = ["assortiment", "tarifs_vente", "stock_initial", "dotations_gratuites"]
# Tables lues en entier : elles n'ont pas de colonne code_pharmacie.
TABLES_SANS_PHARMACIE = ["dim_produit", "dim_fournisseur"]


def verifier_code_pharmacie(code_pharmacie: str) -> str:
    """Refuse un code qui n'a pas la forme PH0000."""
    if not isinstance(code_pharmacie, str) or not FORMAT_CODE_PHARMACIE.match(code_pharmacie):
        raise ValueError(f"Code pharmacie invalide : {code_pharmacie!r} (attendu : PH suivi de 4 chiffres)")
    return code_pharmacie


def _chemin_entrepot(dossier_entrepot: Path, nom_table: str) -> str:
    chemin = Path(dossier_entrepot) / "etoile" / f"{nom_table}.parquet"
    if not chemin.is_file():
        raise FileNotFoundError(f"{chemin} introuvable. Lancez d'abord les phases 1 et 2 de la V3.")
    return str(chemin)


def _chemin_controle(dossier_controle: Path, nom_table: str) -> str:
    chemin = Path(dossier_controle) / "propre" / f"{nom_table}.csv"
    if not chemin.is_file():
        raise FileNotFoundError(f"{chemin} introuvable. Lancez d'abord la phase 1 de la V3.")
    return str(chemin)


def _ouvrir_connexion(code_pharmacie: str, dossier_entrepot: Path, dossier_controle: Path):
    """Base DuckDB en mémoire, avec une table par table lue.

    Seules les lignes de la pharmacie sont chargées (les tables sans code_pharmacie sont lues en entier).
    Le chemin et le code pharmacie sont passés en paramètres SQL, jamais collés dans le texte.
    """
    connexion = duckdb.connect()
    for nom_table in TABLES_ENTREPOT:
        chemin = _chemin_entrepot(dossier_entrepot, nom_table)
        if nom_table in TABLES_SANS_PHARMACIE:
            connexion.execute(f"CREATE TABLE {nom_table} AS SELECT * FROM read_parquet(?)", [chemin])
        else:
            connexion.execute(f"CREATE TABLE {nom_table} AS SELECT * FROM read_parquet(?) WHERE code_pharmacie = ?",
                              [chemin, code_pharmacie])
    for nom_table in TABLES_CONTROLE:
        chemin = _chemin_controle(dossier_controle, nom_table)
        connexion.execute(
            f"CREATE TABLE controle_{nom_table} AS SELECT * FROM read_csv(?, delim=';', decimal_separator=',', "
            "header=true) WHERE code_pharmacie = ?", [chemin, code_pharmacie])
    return connexion


def lister_pharmacies(dossier_entrepot: Path) -> pd.DataFrame:
    """Les pharmacies de l'entrepôt : code_pharmacie, nom_pharmacie, est_pharmacie_test."""
    chemin = _chemin_entrepot(dossier_entrepot, "dim_pharmacie")
    with duckdb.connect() as connexion:
        return connexion.execute(
            "SELECT code_pharmacie, nom_pharmacie, est_pharmacie_test FROM read_parquet(?) ORDER BY code_pharmacie",
            [chemin]).df()


# Requêtes SQL : une par table V2. Le paramètre $pharmacie est le code de la pharmacie.
REQUETES = {
    "dim_pharmacie": """
        SELECT code_pharmacie, nom_pharmacie AS nom
        FROM dim_pharmacie WHERE code_pharmacie = $pharmacie""",

    # Le fournisseur d'un produit dépend de la pharmacie (fournisseur habituel de son assortiment).
    # Un grossiste livre à l'unité, un laboratoire par colis.
    "dim_produit": """
        SELECT produits.code_produit, produits.code_ean13 AS ean13, produits.libelle, produits.marque,
               produits.categorie, produits.contenance, produits.taux_tva,
               assortiment.code_fournisseur_habituel                          AS code_fournisseur,
               CAST(CEIL(fournisseurs.delai_livraison_jours / 7.0) AS INTEGER) AS delai_standard_sem,
               CASE WHEN fournisseurs.type_fournisseur = 'GROSSISTE' THEN 1
                    ELSE produits.unites_par_colis END                         AS conditionnement
        FROM controle_assortiment AS assortiment
        JOIN dim_produit     AS produits     ON produits.code_produit = assortiment.code_produit
        JOIN dim_fournisseur AS fournisseurs ON fournisseurs.code_fournisseur = assortiment.code_fournisseur_habituel
        WHERE assortiment.code_pharmacie = $pharmacie""",

    "dim_assortiment": """
        SELECT assortiment.code_pharmacie, assortiment.code_produit, produits.categorie
        FROM controle_assortiment AS assortiment
        JOIN dim_produit AS produits ON produits.code_produit = assortiment.code_produit
        WHERE assortiment.code_pharmacie = $pharmacie""",

    # Un tarif par année, du 1er janvier au 31 décembre.
    "dim_tarif": """
        SELECT tarifs.code_pharmacie, tarifs.code_produit,
               make_date(tarifs.annee, 1, 1)   AS date_debut,
               make_date(tarifs.annee, 12, 31) AS date_fin,
               produits.prix_achat_ht, tarifs.prix_vente_ttc
        FROM controle_tarifs_vente AS tarifs
        JOIN dim_produit AS produits ON produits.code_produit = tarifs.code_produit
        WHERE tarifs.code_pharmacie = $pharmacie""",

    # La catégorie d'un emplacement = la catégorie la plus diffusée à cet endroit.
    "dim_emplacement": """
        WITH categories AS (
            SELECT diffusions.code_emplacement, produits.categorie, COUNT(*) AS nombre_diffusions
            FROM fait_diffusions AS diffusions
            JOIN dim_produit AS produits ON produits.code_produit = diffusions.code_produit
            WHERE diffusions.code_pharmacie = $pharmacie
            GROUP BY ALL
        ),
        categorie_principale AS (
            SELECT code_emplacement, arg_max(categorie, nombre_diffusions) AS categorie
            FROM categories GROUP BY code_emplacement
        )
        SELECT emplacements.code_pharmacie,
               split_part(emplacements.code_emplacement, '-', 2) AS id_emplacement,
               emplacements.type_emplacement,
               emplacements.libelle_emplacement                 AS libelle,
               categorie_principale.categorie
        FROM dim_emplacement AS emplacements
        LEFT JOIN categorie_principale USING (code_emplacement)
        WHERE emplacements.code_pharmacie = $pharmacie
        ORDER BY id_emplacement""",

    "fait_diffusions": """
        SELECT diffusions.code_diffusion                          AS id_diffusion,
               diffusions.code_pharmacie,
               split_part(diffusions.code_emplacement, '-', 2)    AS id_emplacement,
               diffusions.code_produit,
               produits.categorie,
               diffusions.date_debut,
               diffusions.date_fin,
               diffusions.nombre_semaines                         AS nb_semaines,
               diffusions.code_campagne                           AS campagne
        FROM fait_diffusions AS diffusions
        JOIN dim_produit AS produits ON produits.code_produit = diffusions.code_produit
        WHERE diffusions.code_pharmacie = $pharmacie""",

    # Une commande V2 = un produit commandé une semaine donnée (toutes ses lignes regroupées).
    "fait_commandes": """
        WITH lignes AS (
            SELECT achats.*, DATE_TRUNC('week', achats.date_commande)::DATE AS semaine_commande,
                   achats.date_commande + fournisseurs.delai_livraison_jours  AS date_livraison_prevue
            FROM fait_achats AS achats
            JOIN dim_fournisseur AS fournisseurs ON fournisseurs.code_fournisseur = achats.code_fournisseur
            WHERE achats.code_pharmacie = $pharmacie
        )
        SELECT code_produit || '-' || strftime(semaine_commande, '%Y%m%d') AS id_ligne_commande,
               string_agg(DISTINCT code_commande, ' ')                    AS num_commande,
               code_pharmacie, code_produit, semaine_commande,
               MIN(date_commande)                                         AS date_commande,
               SUM(quantite_commandee)                                    AS quantite_commandee,
               MAX(date_livraison_prevue)                                 AS date_livraison_prevue
        FROM lignes
        GROUP BY code_pharmacie, code_produit, semaine_commande""",

    # Une réception V2 = la commande regroupée ci-dessus, reçue (date de la dernière livraison).
    "fait_receptions": """
        WITH lignes AS (
            SELECT achats.*, DATE_TRUNC('week', achats.date_commande)::DATE AS semaine_commande,
                   achats.date_commande + fournisseurs.delai_livraison_jours  AS date_livraison_prevue
            FROM fait_achats AS achats
            JOIN dim_fournisseur AS fournisseurs ON fournisseurs.code_fournisseur = achats.code_fournisseur
            WHERE achats.code_pharmacie = $pharmacie AND achats.date_reception IS NOT NULL
        ),
        commandes_recues AS (
            SELECT code_produit || '-' || strftime(semaine_commande, '%Y%m%d') AS id_ligne_commande,
                   code_pharmacie, code_produit,
                   MAX(date_reception)                                  AS date_reception,
                   MAX(date_livraison_prevue)                           AS date_livraison_prevue,
                   SUM(quantite_recue + unites_gratuites_recues)        AS quantite_recue
            FROM lignes
            GROUP BY code_pharmacie, code_produit, semaine_commande
        )
        SELECT 'REC-' || id_ligne_commande                          AS num_reception,
               id_ligne_commande, code_pharmacie, code_produit, date_reception,
               DATE_TRUNC('week', date_reception)::DATE             AS semaine_reception,
               quantite_recue,
               CAST(FLOOR(DATE_DIFF('day', date_livraison_prevue, date_reception) / 7.0) AS INTEGER) AS retard_sem
        FROM commandes_recues""",

    # Une ligne par produit de l'assortiment et par semaine complète, même sans vente.
    "fait_ventes_stock": """
        WITH bornes AS (
            SELECT DATE_TRUNC('week', MIN(date_vente))::DATE AS premier_lundi,
                   -- dernière semaine complète : son samedi est au plus tard le dernier jour de vente
                   (DATE_TRUNC('week', MAX(date_vente) + INTERVAL 1 DAY) - INTERVAL 7 DAY)::DATE AS dernier_lundi
            FROM fait_lignes_ventes WHERE code_pharmacie = $pharmacie
        ),
        semaines AS (
            SELECT CAST(lundi AS DATE) AS semaine
            FROM bornes, generate_series(premier_lundi, dernier_lundi, INTERVAL 7 DAY) AS serie(lundi)
        ),
        grille AS (
            SELECT assortiment.code_produit, semaines.semaine
            FROM controle_assortiment AS assortiment, semaines
            WHERE assortiment.code_pharmacie = $pharmacie
        ),
        ventes AS (
            SELECT code_produit, DATE_TRUNC('week', date_vente)::DATE AS semaine,
                   SUM(quantite) AS qte_vendue, SUM(montant_ttc) AS ca_ttc, SUM(montant_ht) AS ca_ht
            FROM fait_lignes_ventes WHERE code_pharmacie = $pharmacie GROUP BY ALL
        ),
        manquants AS (
            SELECT code_produit, DATE_TRUNC('week', date_manquant)::DATE AS semaine,
                   SUM(quantite_non_servie) AS ventes_perdues
            FROM fait_manquants WHERE code_pharmacie = $pharmacie GROUP BY ALL
        ),
        entrees AS (
            -- Unités reçues : commandes (avec unités gratuites) et dotations des laboratoires.
            SELECT code_produit, DATE_TRUNC('week', date_reception)::DATE AS semaine,
                   SUM(quantite_recue + unites_gratuites_recues) AS quantite
            FROM fait_achats WHERE code_pharmacie = $pharmacie AND date_reception IS NOT NULL GROUP BY ALL
            UNION ALL
            SELECT code_produit, DATE_TRUNC('week', date_reception)::DATE AS semaine, SUM(quantite) AS quantite
            FROM controle_dotations_gratuites WHERE code_pharmacie = $pharmacie GROUP BY ALL
        ),
        entrees_par_semaine AS (
            SELECT code_produit, semaine, SUM(quantite) AS qte_recue FROM entrees GROUP BY ALL
        ),
        demarque AS (
            SELECT code_produit, DATE_TRUNC('week', date_demarque)::DATE AS semaine, SUM(quantite) AS qte_demarque
            FROM fait_demarque WHERE code_pharmacie = $pharmacie GROUP BY ALL
        ),
        commandes AS (
            SELECT code_produit, DATE_TRUNC('week', date_commande)::DATE AS semaine,
                   SUM(quantite_commandee) AS qte_commandee
            FROM fait_achats WHERE code_pharmacie = $pharmacie GROUP BY ALL
        ),
        commandes_recues AS (
            -- Quantité commandée des lignes reçues, à la semaine de réception (sert à l'en-cours).
            SELECT code_produit, DATE_TRUNC('week', date_reception)::DATE AS semaine,
                   SUM(quantite_commandee) AS qte_commandee_recue
            FROM fait_achats WHERE code_pharmacie = $pharmacie AND date_reception IS NOT NULL GROUP BY ALL
        ),
        stock_initial AS (
            SELECT code_produit, quantite_en_stock AS stock_initial
            FROM controle_stock_initial WHERE code_pharmacie = $pharmacie
        ),
        semaines_completes AS (
            SELECT grille.code_produit, grille.semaine,
                   COALESCE(ventes.qte_vendue, 0)              AS qte_vendue,
                   COALESCE(manquants.ventes_perdues, 0)       AS ventes_perdues,
                   ROUND(COALESCE(ventes.ca_ttc, 0), 2)         AS ca_ttc,
                   ROUND(COALESCE(ventes.ca_ht, 0), 2)          AS ca_ht,
                   COALESCE(entrees_par_semaine.qte_recue, 0)  AS qte_recue,
                   COALESCE(demarque.qte_demarque, 0)          AS qte_demarque,
                   COALESCE(commandes.qte_commandee, 0)        AS qte_commandee,
                   COALESCE(commandes_recues.qte_commandee_recue, 0) AS qte_commandee_recue,
                   COALESCE(stock_initial.stock_initial, 0)    AS stock_initial
            FROM grille
            LEFT JOIN ventes              USING (code_produit, semaine)
            LEFT JOIN manquants           USING (code_produit, semaine)
            LEFT JOIN entrees_par_semaine USING (code_produit, semaine)
            LEFT JOIN demarque            USING (code_produit, semaine)
            LEFT JOIN commandes           USING (code_produit, semaine)
            LEFT JOIN commandes_recues    USING (code_produit, semaine)
            LEFT JOIN stock_initial       USING (code_produit)
        ),
        avec_stock AS (
            SELECT *,
                   stock_initial + SUM(qte_recue - qte_vendue - qte_demarque)
                       OVER (PARTITION BY code_produit ORDER BY semaine) AS stock_fin,
                   SUM(qte_commandee - qte_commandee_recue)
                       OVER (PARTITION BY code_produit ORDER BY semaine) AS en_cours_fournisseur
            FROM semaines_completes
        )
        SELECT $pharmacie                                            AS code_pharmacie,
               avec_stock.code_produit, avec_stock.semaine,
               stock_fin - qte_recue + qte_vendue + qte_demarque      AS stock_debut,
               qte_recue,
               qte_vendue + ventes_perdues                           AS demande,
               qte_vendue,
               ventes_perdues,
               stock_fin,
               qte_commandee,
               en_cours_fournisseur,
               CASE WHEN ventes_perdues > 0 THEN 1 ELSE 0 END        AS rupture,
               ca_ttc, ca_ht,
               ROUND(stock_fin * produits.prix_achat_ht, 2)           AS valeur_stock_ht
        FROM avec_stock
        JOIN dim_produit AS produits ON produits.code_produit = avec_stock.code_produit
        ORDER BY avec_stock.code_produit, avec_stock.semaine""",
}

# Colonnes entières (DuckDB rend parfois des décimaux pour les sommes).
COLONNES_ENTIERES = ["stock_debut", "qte_recue", "demande", "qte_vendue", "ventes_perdues", "stock_fin",
                     "qte_commandee", "en_cours_fournisseur", "rupture", "quantite_commandee", "quantite_recue"]


def lire_tables_pharmacie(code_pharmacie: str, dossier_entrepot: Path, dossier_controle: Path,
                          noms_tables: list | None = None) -> dict:
    """Les tables V2 d'une pharmacie, lues depuis la V3. Rend {nom de table: DataFrame}."""
    verifier_code_pharmacie(code_pharmacie)
    noms_tables = noms_tables or list(REQUETES)
    tables = {}
    with _ouvrir_connexion(code_pharmacie, dossier_entrepot, dossier_controle) as connexion:
        connu = connexion.execute("SELECT COUNT(*) FROM dim_pharmacie WHERE code_pharmacie = ?",
                                  [code_pharmacie]).fetchone()[0]
        if not connu:
            raise KeyError(f"Pharmacie absente de l'entrepôt : {code_pharmacie}")
        for nom_table in noms_tables:
            table = connexion.execute(REQUETES[nom_table], {"pharmacie": code_pharmacie}).df()
            for colonne in COLONNES_ENTIERES:
                if colonne in table:
                    table[colonne] = table[colonne].astype("int64")
            if "type_emplacement" in table:
                table["type_emplacement"] = table["type_emplacement"].map(TYPES_EMPLACEMENT)
            tables[nom_table] = table
    return tables
