-- =============================================================================
-- 03 — Tables de faits : ce qui s'est passé (ventes, achats, stock).
-- =============================================================================

-- Une ligne par ligne de ticket, avec les montants hors taxes et la marge estimée.
CREATE OR REPLACE TABLE fait_lignes_ventes AS
SELECT lignes.code_ticket,
       lignes.numero_ligne,
       lignes.code_pharmacie,
       lignes.code_produit,
       lignes.date_vente,
       tickets.heure_vente,
       tickets.mode_paiement,
       lignes.quantite,
       lignes.prix_unitaire_ttc,
       lignes.remise_ttc,
       lignes.montant_ttc,
       ROUND(lignes.montant_ttc / (1 + produits.taux_tva / 100), 2)                     AS montant_ht,
       ROUND(lignes.quantite * produits.prix_achat_ht, 2)                               AS cout_achat_ht,
       ROUND(lignes.montant_ttc / (1 + produits.taux_tva / 100)
             - lignes.quantite * produits.prix_achat_ht, 2)                             AS marge_estimee_ht
FROM preparation_lignes_tickets AS lignes
JOIN preparation_tickets  AS tickets  ON tickets.code_ticket = lignes.code_ticket
JOIN preparation_produits AS produits ON produits.code_produit = lignes.code_produit;

-- Une ligne par ticket.
CREATE OR REPLACE TABLE fait_tickets AS
SELECT code_ticket, code_pharmacie, date_vente, heure_vente,
       CAST(LEFT(heure_vente, 2) AS INTEGER) AS heure,
       nombre_lignes, nombre_articles, remise_ttc, montant_ttc, mode_paiement
FROM preparation_tickets;

-- Ventes par pharmacie, produit et jour, avec la mise en avant éventuelle ce jour-là.
CREATE OR REPLACE TABLE fait_ventes_jour AS
WITH ventes AS (
    SELECT code_pharmacie, code_produit, date_vente,
           SUM(quantite)                  AS quantite_vendue,
           SUM(montant_ttc)               AS montant_ttc,
           SUM(montant_ht)                AS montant_ht,
           SUM(marge_estimee_ht)          AS marge_estimee_ht,
           COUNT(DISTINCT code_ticket)    AS nombre_tickets
    FROM fait_lignes_ventes
    GROUP BY code_pharmacie, code_produit, date_vente
),
mises_en_avant AS (
    -- Si un produit est à la fois en tête de gondole et en vitrine, la tête de gondole l'emporte.
    SELECT ventes.code_pharmacie, ventes.code_produit, ventes.date_vente,
           MIN(diffusions.type_emplacement) AS type_mise_en_avant
    FROM ventes
    JOIN preparation_diffusions AS diffusions
      ON diffusions.code_pharmacie = ventes.code_pharmacie
     AND diffusions.code_produit   = ventes.code_produit
     AND ventes.date_vente BETWEEN diffusions.date_debut AND diffusions.date_fin
    GROUP BY ventes.code_pharmacie, ventes.code_produit, ventes.date_vente
)
SELECT ventes.*,
       mises_en_avant.type_mise_en_avant IS NOT NULL AS est_mis_en_avant,
       mises_en_avant.type_mise_en_avant
FROM ventes
LEFT JOIN mises_en_avant USING (code_pharmacie, code_produit, date_vente);

-- Une ligne par ligne de commande, avec ce qui a été reçu.
CREATE OR REPLACE TABLE fait_achats AS
SELECT commandes.code_commande,
       lignes.numero_ligne,
       commandes.code_pharmacie,
       commandes.code_fournisseur,
       lignes.code_produit,
       commandes.date_commande,
       receptions.date_reception,
       DATE_DIFF('day', commandes.date_commande, receptions.date_reception) AS delai_livraison_jours,
       lignes.quantite_commandee,
       lignes.unites_gratuites_prevues,
       receptions.quantite_recue,
       receptions.unites_gratuites_recues,
       receptions.motif_ecart,
       receptions.date_reception IS NULL                                     AS est_en_attente,
       lignes.prix_achat_ht,
       ROUND(receptions.quantite_recue * lignes.prix_achat_ht, 2)             AS valeur_recue_ht,
       ROUND(receptions.unites_gratuites_recues * lignes.prix_achat_ht, 2)    AS valeur_unites_gratuites_ht
FROM preparation_lignes_commande AS lignes
JOIN preparation_commandes AS commandes ON commandes.code_commande = lignes.code_commande
LEFT JOIN preparation_lignes_reception AS receptions
       ON receptions.code_commande = lignes.code_commande
      AND receptions.numero_ligne  = lignes.numero_ligne;

-- Stock de fin de mois, valorisé au prix d'achat.
CREATE OR REPLACE TABLE fait_stock_fin_de_mois AS
SELECT inventaires.code_pharmacie,
       inventaires.code_produit,
       inventaires.date_inventaire,
       strftime(inventaires.date_inventaire, '%Y-%m')                 AS mois,
       inventaires.quantite_en_stock,
       ROUND(inventaires.quantite_en_stock * produits.prix_achat_ht, 2) AS valeur_stock_ht
FROM preparation_inventaires AS inventaires
JOIN preparation_produits AS produits ON produits.code_produit = inventaires.code_produit;

CREATE OR REPLACE TABLE fait_demarque AS
SELECT demarque.code_pharmacie, demarque.code_produit, demarque.date_demarque, demarque.quantite, demarque.motif,
       ROUND(demarque.quantite * produits.prix_achat_ht, 2) AS valeur_perdue_ht
FROM preparation_demarque AS demarque
JOIN preparation_produits AS produits ON produits.code_produit = demarque.code_produit;

-- Ventes perdues : unités demandées mais pas servies, faute de stock.
-- Le chiffre d'affaires perdu est estimé au prix public conseillé.
CREATE OR REPLACE TABLE fait_manquants AS
SELECT manquants.code_pharmacie, manquants.code_produit, manquants.date_manquant, manquants.quantite_non_servie,
       ROUND(manquants.quantite_non_servie * produits.prix_public_conseille_ttc, 2) AS chiffre_affaires_perdu_estime_ttc
FROM preparation_manquants AS manquants
JOIN preparation_produits AS produits ON produits.code_produit = manquants.code_produit;

CREATE OR REPLACE TABLE fait_diffusions AS
SELECT code_diffusion, code_pharmacie, code_emplacement, type_emplacement, code_produit,
       date_debut, date_fin, nombre_semaines, code_campagne
FROM preparation_diffusions;
