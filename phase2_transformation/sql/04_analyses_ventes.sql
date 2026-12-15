-- =============================================================================
-- 04 — Analyses des ventes : chiffres mensuels, classement ABC, saisonnalité.
-- =============================================================================

-- Ventes par pharmacie, mois et catégorie.
CREATE OR REPLACE TABLE analyse_ventes_mensuelles AS
SELECT ventes.code_pharmacie,
       strftime(ventes.date_vente, '%Y-%m')    AS mois,
       produits.categorie,
       SUM(ventes.quantite_vendue)             AS quantite_vendue,
       ROUND(SUM(ventes.montant_ttc), 2)       AS chiffre_affaires_ttc,
       ROUND(SUM(ventes.montant_ht), 2)        AS chiffre_affaires_ht,
       ROUND(SUM(ventes.marge_estimee_ht), 2)  AS marge_estimee_ht,
       ROUND(100 * SUM(ventes.marge_estimee_ht) / NULLIF(SUM(ventes.montant_ht), 0), 1) AS taux_de_marge_pourcent
FROM fait_ventes_jour AS ventes
JOIN dim_produit AS produits ON produits.code_produit = ventes.code_produit
GROUP BY ventes.code_pharmacie, mois, produits.categorie;

-- Fréquentation et panier moyen par pharmacie et par mois.
CREATE OR REPLACE TABLE analyse_tickets_mensuels AS
SELECT code_pharmacie,
       strftime(date_vente, '%Y-%m')               AS mois,
       COUNT(*)                                    AS nombre_tickets,
       COUNT(DISTINCT date_vente)                  AS jours_ouverts,
       ROUND(COUNT(*) / COUNT(DISTINCT date_vente), 1) AS tickets_par_jour,
       ROUND(AVG(montant_ttc), 2)                  AS panier_moyen_ttc,
       ROUND(AVG(nombre_articles), 2)              AS articles_par_ticket,
       ROUND(SUM(montant_ttc), 2)                  AS chiffre_affaires_ttc
FROM fait_tickets
GROUP BY code_pharmacie, mois;

-- Classement ABC par pharmacie, sur les 12 derniers mois :
--   A = produits qui font les premiers 80 % du chiffre d'affaires,
--   B = les 15 % suivants, C = les 5 % restants.
CREATE OR REPLACE TABLE analyse_abc_produits AS
WITH periode AS (
    SELECT MAX(date_vente) AS dernier_jour, MAX(date_vente) - INTERVAL 1 YEAR AS premier_jour_exclu
    FROM fait_ventes_jour
),
chiffre_par_produit AS (
    SELECT ventes.code_pharmacie, ventes.code_produit,
           SUM(ventes.quantite_vendue) AS quantite_vendue_12_mois,
           SUM(ventes.montant_ht)      AS chiffre_affaires_ht_12_mois
    FROM fait_ventes_jour AS ventes, periode
    WHERE ventes.date_vente > periode.premier_jour_exclu
    GROUP BY ventes.code_pharmacie, ventes.code_produit
),
cumul AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY code_pharmacie ORDER BY chiffre_affaires_ht_12_mois DESC, code_produit) AS rang,
           SUM(chiffre_affaires_ht_12_mois) OVER (PARTITION BY code_pharmacie ORDER BY chiffre_affaires_ht_12_mois DESC,
               code_produit ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
             / SUM(chiffre_affaires_ht_12_mois) OVER (PARTITION BY code_pharmacie) AS part_cumulee
    FROM chiffre_par_produit
)
SELECT code_pharmacie, code_produit, rang, quantite_vendue_12_mois,
       ROUND(chiffre_affaires_ht_12_mois, 2) AS chiffre_affaires_ht_12_mois,
       ROUND(100 * part_cumulee, 2)          AS part_cumulee_pourcent,
       CASE WHEN part_cumulee <= 0.80 THEN 'A' WHEN part_cumulee <= 0.95 THEN 'B' ELSE 'C' END AS classe_abc
FROM cumul;

-- Saisonnalité par catégorie : indice 1,0 = mois moyen ; 2,0 = mois deux fois plus fort.
-- La pharmacie test (sans saison) est exclue.
CREATE OR REPLACE TABLE analyse_saisonnalite_categories AS
WITH ventes_par_mois AS (
    SELECT produits.categorie,
           strftime(ventes.date_vente, '%Y-%m') AS mois,
           MONTH(ventes.date_vente)            AS numero_mois,
           SUM(ventes.quantite_vendue)         AS quantite_vendue
    FROM fait_ventes_jour AS ventes
    JOIN dim_produit   AS produits   ON produits.code_produit = ventes.code_produit
    JOIN dim_pharmacie AS pharmacies ON pharmacies.code_pharmacie = ventes.code_pharmacie
    WHERE NOT pharmacies.est_pharmacie_test
    GROUP BY produits.categorie, mois, numero_mois
),
moyenne_par_mois_de_l_annee AS (
    SELECT categorie, numero_mois, AVG(quantite_vendue) AS quantite_moyenne
    FROM ventes_par_mois
    GROUP BY categorie, numero_mois
)
SELECT categorie, numero_mois,
       ROUND(quantite_moyenne, 1) AS quantite_moyenne_du_mois,
       ROUND(quantite_moyenne / AVG(quantite_moyenne) OVER (PARTITION BY categorie), 3) AS indice_saisonnier
FROM moyenne_par_mois_de_l_annee;
