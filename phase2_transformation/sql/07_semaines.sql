-- =============================================================================
-- 07 — Ventes et stock par semaine : la base des analyses reprises de la V2
--      (fiche produit, fiche emplacement, parc, prévision, risque de rupture).
-- Une semaine = du lundi au samedi (le dimanche est fermé). Elle est désignée par son lundi.
-- Seules les semaines complètes sont gardées.
-- =============================================================================

-- Les semaines complètes de la période.
CREATE OR REPLACE TABLE preparation_semaines AS
WITH bornes AS (
    SELECT DATE_TRUNC('week', MIN(date_vente))::DATE AS premier_lundi,
           -- Dernière semaine complète : son samedi tombe au plus tard le dernier jour de vente.
           (DATE_TRUNC('week', MAX(date_vente) + INTERVAL 1 DAY) - INTERVAL 7 DAY)::DATE AS dernier_lundi
    FROM preparation_tickets
)
SELECT CAST(lundi AS DATE) AS semaine
FROM bornes, generate_series(premier_lundi, dernier_lundi, INTERVAL 7 DAY) AS serie(lundi);

-- Une ligne par pharmacie, produit de l'assortiment et semaine complète, même sans vente.
--   demande      = ventes + manquants (unités demandées mais pas servies)
--   rupture      = au moins un manquant dans la semaine
--   stock_fin    = stock initial + entrées (réceptions, unités gratuites, dotations) - ventes - démarque
--   en_cours_fournisseur = unités commandées et pas encore reçues
CREATE OR REPLACE TABLE fait_ventes_stock_semaine AS
WITH grille AS (
    SELECT assortiment.code_pharmacie, assortiment.code_produit, semaines.semaine
    FROM preparation_assortiment AS assortiment, preparation_semaines AS semaines
),
ventes AS (
    SELECT code_pharmacie, code_produit, DATE_TRUNC('week', date_vente)::DATE AS semaine,
           SUM(quantite) AS quantite_vendue, SUM(montant_ttc) AS montant_ttc
    FROM preparation_lignes_tickets GROUP BY ALL
),
manquants AS (
    SELECT code_pharmacie, code_produit, DATE_TRUNC('week', date_manquant)::DATE AS semaine,
           SUM(quantite_non_servie) AS ventes_perdues
    FROM preparation_manquants GROUP BY ALL
),
lignes_achats AS (
    SELECT commandes.code_pharmacie, lignes.code_produit, commandes.date_commande, lignes.quantite_commandee,
           receptions.date_reception, receptions.quantite_recue + receptions.unites_gratuites_recues AS quantite_entree
    FROM preparation_lignes_commande AS lignes
    JOIN preparation_commandes AS commandes ON commandes.code_commande = lignes.code_commande
    LEFT JOIN preparation_lignes_reception AS receptions
           ON receptions.code_commande = lignes.code_commande AND receptions.numero_ligne = lignes.numero_ligne
),
entrees AS (
    SELECT code_pharmacie, code_produit, DATE_TRUNC('week', date_reception)::DATE AS semaine, quantite_entree AS quantite
    FROM lignes_achats WHERE date_reception IS NOT NULL
    UNION ALL
    SELECT code_pharmacie, code_produit, DATE_TRUNC('week', date_reception)::DATE, quantite
    FROM preparation_dotations
),
entrees_par_semaine AS (
    SELECT code_pharmacie, code_produit, semaine, SUM(quantite) AS quantite_recue FROM entrees GROUP BY ALL
),
demarque AS (
    SELECT code_pharmacie, code_produit, DATE_TRUNC('week', date_demarque)::DATE AS semaine,
           SUM(quantite) AS quantite_demarque
    FROM preparation_demarque GROUP BY ALL
),
commandes AS (
    SELECT code_pharmacie, code_produit, DATE_TRUNC('week', date_commande)::DATE AS semaine,
           SUM(quantite_commandee) AS quantite_commandee
    FROM lignes_achats GROUP BY ALL
),
commandes_recues AS (
    -- Quantité commandée des lignes reçues, à la semaine de réception : elle quitte l'en-cours.
    SELECT code_pharmacie, code_produit, DATE_TRUNC('week', date_reception)::DATE AS semaine,
           SUM(quantite_commandee) AS quantite_commandee_recue
    FROM lignes_achats WHERE date_reception IS NOT NULL GROUP BY ALL
),
semaines_remplies AS (
    SELECT grille.code_pharmacie, grille.code_produit, grille.semaine,
           COALESCE(ventes.quantite_vendue, 0)                     AS quantite_vendue,
           ROUND(COALESCE(ventes.montant_ttc, 0), 2)               AS montant_ttc,
           COALESCE(manquants.ventes_perdues, 0)                   AS ventes_perdues,
           COALESCE(entrees_par_semaine.quantite_recue, 0)         AS quantite_recue,
           COALESCE(demarque.quantite_demarque, 0)                 AS quantite_demarque,
           COALESCE(commandes.quantite_commandee, 0)               AS quantite_commandee,
           COALESCE(commandes_recues.quantite_commandee_recue, 0)  AS quantite_commandee_recue,
           COALESCE(stock_initial.quantite_en_stock, 0)            AS stock_initial
    FROM grille
    LEFT JOIN ventes              USING (code_pharmacie, code_produit, semaine)
    LEFT JOIN manquants           USING (code_pharmacie, code_produit, semaine)
    LEFT JOIN entrees_par_semaine USING (code_pharmacie, code_produit, semaine)
    LEFT JOIN demarque            USING (code_pharmacie, code_produit, semaine)
    LEFT JOIN commandes           USING (code_pharmacie, code_produit, semaine)
    LEFT JOIN commandes_recues    USING (code_pharmacie, code_produit, semaine)
    LEFT JOIN preparation_stock_initial AS stock_initial USING (code_pharmacie, code_produit)
),
avec_stock AS (
    SELECT *,
           stock_initial + SUM(quantite_recue - quantite_vendue - quantite_demarque)
               OVER (PARTITION BY code_pharmacie, code_produit ORDER BY semaine) AS stock_fin,
           SUM(quantite_commandee - quantite_commandee_recue)
               OVER (PARTITION BY code_pharmacie, code_produit ORDER BY semaine) AS en_cours_fournisseur
    FROM semaines_remplies
)
SELECT code_pharmacie, code_produit, semaine,
       CAST(stock_fin - quantite_recue + quantite_vendue + quantite_demarque AS INTEGER) AS stock_debut,
       CAST(quantite_recue AS INTEGER)                    AS quantite_recue,
       CAST(quantite_vendue + ventes_perdues AS INTEGER)  AS demande,
       CAST(quantite_vendue AS INTEGER)                   AS quantite_vendue,
       CAST(ventes_perdues AS INTEGER)                    AS ventes_perdues,
       CAST(quantite_demarque AS INTEGER)                 AS quantite_demarque,
       CAST(stock_fin AS INTEGER)                         AS stock_fin,
       CAST(quantite_commandee AS INTEGER)                AS quantite_commandee,
       CAST(en_cours_fournisseur AS INTEGER)              AS en_cours_fournisseur,
       ventes_perdues > 0                                 AS est_en_rupture,
       montant_ttc
FROM avec_stock
ORDER BY code_pharmacie, code_produit, semaine;

-- Une ligne par diffusion et par semaine diffusée (une diffusion de 3 semaines donne 3 lignes).
-- Les semaines après la fin des données sont écartées.
CREATE OR REPLACE TABLE fait_diffusions_semaine AS
SELECT diffusions.code_diffusion, diffusions.code_pharmacie, diffusions.code_emplacement,
       diffusions.type_emplacement, diffusions.code_produit, diffusions.code_campagne,
       CAST(diffusions.date_debut + INTERVAL (numero_semaine * 7) DAY AS DATE) AS semaine
FROM preparation_diffusions AS diffusions,
     generate_series(0, diffusions.nombre_semaines - 1) AS serie(numero_semaine)
WHERE CAST(diffusions.date_debut + INTERVAL (numero_semaine * 7) DAY AS DATE)
      <= (SELECT MAX(semaine) FROM preparation_semaines);
