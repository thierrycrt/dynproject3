-- =============================================================================
-- 06 — Analyses des achats et du stock : unités gratuites, service fournisseur, couverture.
-- =============================================================================

-- Unités gratuites obtenues, par fournisseur et par année.
CREATE OR REPLACE TABLE analyse_unites_gratuites AS
SELECT achats.code_fournisseur,
       fournisseurs.raison_sociale,
       fournisseurs.type_fournisseur,
       YEAR(achats.date_commande)                         AS annee,
       SUM(achats.quantite_recue)                         AS quantite_achetee_recue,
       SUM(achats.unites_gratuites_recues)                AS unites_gratuites_recues,
       ROUND(100 * SUM(achats.unites_gratuites_recues) / NULLIF(SUM(achats.quantite_recue), 0), 2) AS taux_gratuite_pourcent,
       ROUND(SUM(achats.valeur_recue_ht), 2)              AS valeur_achats_ht,
       ROUND(SUM(achats.valeur_unites_gratuites_ht), 2)   AS valeur_unites_gratuites_ht
FROM fait_achats AS achats
JOIN dim_fournisseur AS fournisseurs ON fournisseurs.code_fournisseur = achats.code_fournisseur
WHERE NOT achats.est_en_attente
GROUP BY achats.code_fournisseur, fournisseurs.raison_sociale, fournisseurs.type_fournisseur, annee;

-- Qualité de service des fournisseurs : lignes livrées complètes, partielles, en rupture ; délai moyen.
CREATE OR REPLACE TABLE analyse_service_fournisseurs AS
SELECT achats.code_fournisseur,
       fournisseurs.raison_sociale,
       COUNT(*)                                                                    AS lignes_recues,
       COUNT(*) FILTER (WHERE achats.motif_ecart IS NULL)                          AS lignes_completes,
       COUNT(*) FILTER (WHERE achats.motif_ecart = 'LIVRAISON_PARTIELLE')          AS lignes_partielles,
       COUNT(*) FILTER (WHERE achats.motif_ecart = 'RUPTURE_FOURNISSEUR')          AS lignes_en_rupture,
       ROUND(100 * COUNT(*) FILTER (WHERE achats.motif_ecart IS NULL) / COUNT(*), 2) AS taux_service_pourcent,
       ROUND(AVG(achats.delai_livraison_jours), 2)                                 AS delai_moyen_jours
FROM fait_achats AS achats
JOIN dim_fournisseur AS fournisseurs ON fournisseurs.code_fournisseur = achats.code_fournisseur
WHERE NOT achats.est_en_attente
GROUP BY achats.code_fournisseur, fournisseurs.raison_sociale;

-- Stock et couverture par pharmacie et par mois.
-- Couverture = nombre de jours de vente que le stock de fin de mois permet de tenir.
CREATE OR REPLACE TABLE analyse_stock_mensuel AS
WITH stock AS (
    SELECT code_pharmacie, mois,
           SUM(quantite_en_stock)                       AS unites_en_stock,
           SUM(valeur_stock_ht)                         AS valeur_stock_ht,
           COUNT(*) FILTER (WHERE quantite_en_stock = 0) AS produits_a_zero
    FROM fait_stock_fin_de_mois
    GROUP BY code_pharmacie, mois
),
ventes AS (
    SELECT code_pharmacie, strftime(date_vente, '%Y-%m') AS mois,
           SUM(cout_achat_ht)                AS cout_des_ventes_ht,
           COUNT(DISTINCT date_vente)        AS jours_ouverts
    FROM fait_lignes_ventes
    GROUP BY code_pharmacie, mois
),
pertes AS (
    SELECT code_pharmacie, strftime(date_demarque, '%Y-%m') AS mois, SUM(valeur_perdue_ht) AS demarque_ht
    FROM fait_demarque
    GROUP BY code_pharmacie, mois
)
SELECT stock.code_pharmacie, stock.mois,
       stock.unites_en_stock,
       ROUND(stock.valeur_stock_ht, 2)                                     AS valeur_stock_ht,
       stock.produits_a_zero,
       ROUND(ventes.cout_des_ventes_ht, 2)                                 AS cout_des_ventes_ht,
       ROUND(stock.valeur_stock_ht / NULLIF(ventes.cout_des_ventes_ht / ventes.jours_ouverts, 0), 1) AS couverture_jours,
       ROUND(COALESCE(pertes.demarque_ht, 0), 2)                           AS demarque_ht
FROM stock
LEFT JOIN ventes USING (code_pharmacie, mois)
LEFT JOIN pertes USING (code_pharmacie, mois);
