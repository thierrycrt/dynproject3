"""Contrôles d'intégrité exécutés en SQL sur la base DuckDB (ouverte en lecture seule)."""
from __future__ import annotations

from pathlib import Path

import duckdb

CONTROLES = [
    ("S01", "bilan de stock déséquilibré (début + entrées - sorties != fin)",
     "SELECT count(*) FROM v_bilan_stock_mensuel WHERE NOT equilibre"),
    ("S02", "stock négatif un jour donné",
     """WITH init AS (SELECT code_pharmacie, code_produit, stock FROM inventaires
                     WHERE date_inventaire = (SELECT min(date_inventaire) FROM inventaires)),
             jour AS (SELECT code_pharmacie, code_produit, date_mouvement, sum(quantite) AS q
                      FROM mouvements_stock GROUP BY ALL),
             j AS (SELECT *, sum(q) OVER (PARTITION BY code_pharmacie, code_produit ORDER BY date_mouvement) AS cumul
                   FROM jour)
        SELECT count(*) FROM j JOIN init USING (code_pharmacie, code_produit) WHERE init.stock + j.cumul < 0"""),
    ("S03", "ticket dont le montant ou le nombre de lignes diffère de ses lignes",
     """SELECT count(*) FROM ventes_entetes e
        LEFT JOIN (SELECT id_ticket, sum(montant_ttc) m, count(*) n, sum(quantite) q
                   FROM ventes_lignes GROUP BY ALL) l USING (id_ticket)
        WHERE l.m IS NULL OR e.montant_ttc <> l.m OR e.nb_lignes <> l.n OR e.nb_articles <> l.q"""),
    ("S04", "commande livrable dans la période sans réception",
     """SELECT count(*) FROM commandes_lignes c JOIN commandes_entetes e USING (num_commande)
        LEFT JOIN receptions_lignes r ON r.num_commande = c.num_commande AND r.num_ligne = c.num_ligne
        WHERE e.date_livraison_prevue <= (SELECT max(date_inventaire) FROM inventaires) AND r.num_reception IS NULL"""),
    ("S05", "vente un dimanche",
     "SELECT count(*) FROM ventes_entetes WHERE dayofweek(date_vente) = 0"),
    ("S06", "journal de stock différent des ventes",
     """SELECT count(*) FROM (
          SELECT code_pharmacie, code_produit, date_vente AS d, sum(quantite) AS q FROM v_lignes_vente GROUP BY ALL) v
        FULL JOIN (
          SELECT code_pharmacie, code_produit, date_mouvement AS d, -sum(quantite) AS q FROM mouvements_stock
          WHERE type_mouvement = 'VENTE' GROUP BY ALL) m USING (code_pharmacie, code_produit, d)
        WHERE v.q IS DISTINCT FROM m.q"""),
    ("S07", "vente d'un produit non référencé dans la pharmacie",
     """SELECT count(*) FROM v_lignes_vente v ANTI JOIN assortiment a USING (code_pharmacie, code_produit)"""),
    # Rien n'est jeté : chaque ligne reçue est soit acceptée, soit en quarantaine.
    ("S08", "table où lignes reçues != acceptées + quarantaine (ligne perdue)",
     "SELECT count(*) FROM v_qualite_tables WHERE lignes_recues <> lignes_acceptees + lignes_en_quarantaine"),
    ("S09", "fichier dont la copie brute n'a pas le bon nombre de lignes",
     """SELECT count(*) FROM sources s LEFT JOIN (
            SELECT _fichier AS fichier, count(*) AS n FROM (
                SELECT _fichier FROM brut.lignes_illisibles
                UNION ALL SELECT _fichier FROM brut.ventes_lignes UNION ALL SELECT _fichier FROM brut.ventes_entetes
                UNION ALL SELECT _fichier FROM brut.mouvements_stock UNION ALL SELECT _fichier FROM brut.inventaires
                UNION ALL SELECT _fichier FROM brut.commandes_lignes UNION ALL SELECT _fichier FROM brut.commandes_entetes
                UNION ALL SELECT _fichier FROM brut.receptions_lignes UNION ALL SELECT _fichier FROM brut.receptions_entetes
                UNION ALL SELECT _fichier FROM brut.produits UNION ALL SELECT _fichier FROM brut.pharmacies
                UNION ALL SELECT _fichier FROM brut.fournisseurs UNION ALL SELECT _fichier FROM brut.assortiment
                UNION ALL SELECT _fichier FROM brut.tarifs_vente UNION ALL SELECT _fichier FROM brut.emplacements
                UNION ALL SELECT _fichier FROM brut.conditions_commerciales
                UNION ALL SELECT _fichier FROM brut.ruptures_fournisseurs UNION ALL SELECT _fichier FROM brut.campagnes
                UNION ALL SELECT _fichier FROM brut.diffusions) GROUP BY _fichier) b USING (fichier)
        WHERE s.table_source NOT LIKE 'verite.%' AND s.nb_lignes IS DISTINCT FROM b.n"""),
]


def verifier(base: Path) -> list[tuple[str, str, int]]:
    con = duckdb.connect(str(base), read_only=True)
    try:
        return [(code, lib, con.execute(sql).fetchall()[0][0]) for code, lib, sql in CONTROLES]
    finally:
        con.close()
