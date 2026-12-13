-- Vues analytiques prêtes à l'emploi pour les modules 3 (statistiques), 4 (contrefactuel) et 5 (prévision).

-- Lignes de vente enrichies (une ligne = un produit dans un ticket)
CREATE VIEW v_lignes_vente AS
SELECT l.id_ticket, e.code_pharmacie, l.date_vente, e.heure_vente, l.code_produit,
       p.categorie, p.marque, l.quantite, l.prix_unitaire_ttc, l.remise_ttc, l.montant_ttc,
       round(l.montant_ttc / (1 + p.taux_tva / 100), 2) AS montant_ht
FROM ventes_lignes l
JOIN ventes_entetes e USING (id_ticket)
JOIN produits p USING (code_produit);

-- Ventes par pharmacie x produit x jour (jours avec vente uniquement)
CREATE VIEW v_ventes_jour AS
SELECT code_pharmacie, code_produit, date_vente, sum(quantite) AS quantite, sum(montant_ttc) AS ca_ttc
FROM v_lignes_vente
GROUP BY ALL;

-- Calendrier des jours d'ouverture observés (au moins un ticket)
CREATE VIEW v_jours_ouverts AS
SELECT DISTINCT code_pharmacie, date_vente AS jour FROM ventes_entetes;

-- Présence d'une diffusion (TG / vitrine) par pharmacie x produit x jour
CREATE VIEW v_diffusion_jour AS
SELECT d.code_pharmacie, d.code_produit, CAST(j.jour AS DATE) AS jour,
       bool_or(d.type_emplacement = 'TETE_GONDOLE') AS en_tete_gondole,
       bool_or(d.type_emplacement = 'VITRINE') AS en_vitrine,
       count(*) AS nb_diffusions
FROM diffusions d, generate_series(d.date_debut, d.date_fin, INTERVAL 1 DAY) AS j(jour)
GROUP BY ALL;

-- Indicateurs mensuels par pharmacie
CREATE VIEW v_kpi_mensuel_pharmacie AS
SELECT code_pharmacie, date_trunc('month', date_vente)::DATE AS mois,
       count(*) AS nb_tickets, sum(nb_articles) AS nb_articles,
       sum(montant_ttc) AS ca_ttc, round(avg(montant_ttc), 2) AS panier_moyen_ttc
FROM ventes_entetes
GROUP BY ALL;

-- Réceptions détaillées avec fournisseur et type
CREATE VIEW v_receptions AS
SELECT e.code_pharmacie, e.code_fournisseur, e.type_reception, l.*
FROM receptions_lignes l JOIN receptions_entetes e USING (num_reception);

-- Taux de service des fournisseurs (quantités livrées / commandées)
CREATE VIEW v_taux_service_fournisseur AS
SELECT f.code_fournisseur, f.raison_sociale, f.type_fournisseur,
       count(*) AS nb_lignes,
       sum(r.qte_commandee) AS qte_commandee, sum(r.qte_recue) AS qte_recue, sum(r.qte_ug) AS qte_ug,
       round(sum(r.qte_recue) / sum(r.qte_commandee), 4) AS taux_service,
       count(*) FILTER (WHERE r.motif_ecart = 'RUPTURE_FOURNISSEUR') AS nb_manquants
FROM v_receptions r JOIN fournisseurs f USING (code_fournisseur)
WHERE r.type_reception = 'COMMANDE'
GROUP BY ALL;

-- Bilan de stock entre deux inventaires : vérifie stock(fin) = stock(début) + entrées - sorties
CREATE VIEW v_bilan_stock_mensuel AS
WITH inv AS (
    SELECT code_pharmacie, code_produit, date_inventaire, stock,
           lag(stock) OVER w AS stock_debut, lag(date_inventaire) OVER w AS date_debut
    FROM inventaires
    WINDOW w AS (PARTITION BY code_pharmacie, code_produit ORDER BY date_inventaire)
)
SELECT i.code_pharmacie, i.code_produit, i.date_inventaire AS fin_periode, i.stock_debut,
       coalesce(sum(m.quantite) FILTER (WHERE m.quantite > 0), 0) AS entrees,
       coalesce(-sum(m.quantite) FILTER (WHERE m.type_mouvement = 'VENTE'), 0) AS ventes,
       coalesce(-sum(m.quantite) FILTER (WHERE m.type_mouvement = 'DEMARQUE'), 0) AS demarque,
       i.stock AS stock_fin,
       i.stock_debut + coalesce(sum(m.quantite), 0) = i.stock AS equilibre
FROM inv i
LEFT JOIN mouvements_stock m
       ON m.code_pharmacie = i.code_pharmacie AND m.code_produit = i.code_produit
      AND m.date_mouvement > i.date_debut AND m.date_mouvement <= i.date_inventaire
WHERE i.stock_debut IS NOT NULL
GROUP BY i.code_pharmacie, i.code_produit, i.date_inventaire, i.stock_debut, i.stock;
