-- =============================================================================
-- 02 — Dimensions du schéma en étoile : qui, quoi, où, quand.
-- =============================================================================

-- Calendrier : un jour par ligne, du premier au dernier jour de vente.
CREATE OR REPLACE TABLE dim_date AS
WITH bornes AS (
    SELECT MIN(date_vente) AS premier_jour, MAX(date_vente) AS dernier_jour
    FROM preparation_tickets
),
jours AS (
    SELECT CAST(jour AS DATE) AS date_jour
    FROM bornes, generate_series(premier_jour, dernier_jour, INTERVAL 1 DAY) AS serie(jour)
),
jours_avec_ventes AS (
    SELECT DISTINCT date_vente FROM preparation_tickets
)
SELECT jours.date_jour,
       YEAR(jours.date_jour)                       AS annee,
       MONTH(jours.date_jour)                      AS numero_mois,
       strftime(jours.date_jour, '%Y-%m')          AS mois,
       QUARTER(jours.date_jour)                    AS trimestre,
       ISODOW(jours.date_jour)                     AS jour_semaine,          -- 1 = lundi, 7 = dimanche
       CASE ISODOW(jours.date_jour)
           WHEN 1 THEN 'lundi' WHEN 2 THEN 'mardi' WHEN 3 THEN 'mercredi' WHEN 4 THEN 'jeudi'
           WHEN 5 THEN 'vendredi' WHEN 6 THEN 'samedi' ELSE 'dimanche' END AS nom_jour,
       DATE_TRUNC('week', jours.date_jour)::DATE   AS lundi_de_la_semaine,
       DAYOFYEAR(jours.date_jour)                  AS jour_annee,
       CASE WHEN MONTH(jours.date_jour) IN (12, 1, 2) THEN 'hiver'
            WHEN MONTH(jours.date_jour) IN (3, 4, 5)  THEN 'printemps'
            WHEN MONTH(jours.date_jour) IN (6, 7, 8)  THEN 'été'
            ELSE 'automne' END                     AS saison,
       -- Un jour est « ouvert » si au moins une pharmacie a vendu ce jour-là.
       jours_avec_ventes.date_vente IS NOT NULL    AS est_ouvert
FROM jours
LEFT JOIN jours_avec_ventes ON jours_avec_ventes.date_vente = jours.date_jour;

CREATE OR REPLACE TABLE dim_fournisseur AS
SELECT code_fournisseur, raison_sociale, type_fournisseur, delai_livraison_jours
FROM preparation_fournisseurs;

CREATE OR REPLACE TABLE dim_produit AS
SELECT produits.code_produit,
       produits.code_ean13,
       produits.libelle,
       produits.marque,
       produits.categorie,
       produits.contenance,
       produits.taux_tva,
       produits.prix_achat_ht,
       produits.prix_public_conseille_ttc,
       produits.unites_par_colis,
       produits.code_laboratoire,
       laboratoires.raison_sociale AS nom_laboratoire,
       CASE WHEN produits.prix_public_conseille_ttc < 10 THEN 'moins de 10 €'
            WHEN produits.prix_public_conseille_ttc < 20 THEN '10 à 20 €'
            WHEN produits.prix_public_conseille_ttc < 40 THEN '20 à 40 €'
            ELSE '40 € et plus' END AS tranche_de_prix
FROM preparation_produits AS produits
LEFT JOIN preparation_fournisseurs AS laboratoires ON laboratoires.code_fournisseur = produits.code_laboratoire;

CREATE OR REPLACE TABLE dim_pharmacie AS
SELECT code_pharmacie, nom_pharmacie, code_postal, ville, region, typologie, taille, surface_m2,
       nombre_tetes_de_gondole, nombre_vitrines, code_grossiste_principal, est_pharmacie_test
FROM preparation_pharmacies;

CREATE OR REPLACE TABLE dim_emplacement AS
SELECT code_emplacement, code_pharmacie, type_emplacement, libelle_emplacement
FROM preparation_emplacements;

-- Produits vendus par chaque pharmacie, avec leur fournisseur habituel.
CREATE OR REPLACE TABLE dim_assortiment AS
SELECT assortiment.code_pharmacie, assortiment.code_produit, assortiment.code_fournisseur_habituel,
       fournisseurs.type_fournisseur, fournisseurs.delai_livraison_jours
FROM preparation_assortiment AS assortiment
JOIN preparation_fournisseurs AS fournisseurs ON fournisseurs.code_fournisseur = assortiment.code_fournisseur_habituel;

-- Prix de vente TTC de chaque pharmacie, un par produit et par année (revu chaque 1er janvier).
CREATE OR REPLACE TABLE dim_tarif_vente AS
SELECT code_pharmacie, code_produit, annee, prix_vente_ttc
FROM preparation_tarifs;
