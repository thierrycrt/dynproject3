-- Vues du rapport qualité : combien de lignes reçues, acceptées, mises en quarantaine, et pourquoi.

-- Une ligne par table : lignes du fichier, acceptées, en quarantaine, corrigées.
CREATE VIEW v_qualite_tables AS
WITH recues AS (SELECT table_source, sum(nb_lignes) AS lignes_recues FROM sources GROUP BY table_source),
     rejetees AS (SELECT table_source, count(*) AS lignes_en_quarantaine FROM quarantaine GROUP BY table_source),
     corrigees AS (SELECT table_source, count(DISTINCT (fichier, ligne)) AS lignes_corrigees
                   FROM journal_corrections GROUP BY table_source),
     acceptees AS (
        SELECT 'fournisseurs' AS table_source, count(*) AS lignes_acceptees FROM fournisseurs
        UNION ALL SELECT 'pharmacies', count(*) FROM pharmacies
        UNION ALL SELECT 'produits', count(*) FROM produits
        UNION ALL SELECT 'assortiment', count(*) FROM assortiment
        UNION ALL SELECT 'tarifs_vente', count(*) FROM tarifs_vente
        UNION ALL SELECT 'emplacements', count(*) FROM emplacements
        UNION ALL SELECT 'conditions_commerciales', count(*) FROM conditions_commerciales
        UNION ALL SELECT 'ruptures_fournisseurs', count(*) FROM ruptures_fournisseurs
        UNION ALL SELECT 'campagnes', count(*) FROM campagnes
        UNION ALL SELECT 'diffusions', count(*) FROM diffusions
        UNION ALL SELECT 'commandes_entetes', count(*) FROM commandes_entetes
        UNION ALL SELECT 'commandes_lignes', count(*) FROM commandes_lignes
        UNION ALL SELECT 'receptions_entetes', count(*) FROM receptions_entetes
        UNION ALL SELECT 'receptions_lignes', count(*) FROM receptions_lignes
        UNION ALL SELECT 'ventes_entetes', count(*) FROM ventes_entetes
        UNION ALL SELECT 'ventes_lignes', count(*) FROM ventes_lignes
        UNION ALL SELECT 'inventaires', count(*) FROM inventaires
        UNION ALL SELECT 'mouvements_stock', count(*) FROM mouvements_stock)
SELECT recues.table_source, recues.lignes_recues,
       coalesce(acceptees.lignes_acceptees, 0) AS lignes_acceptees,
       coalesce(rejetees.lignes_en_quarantaine, 0) AS lignes_en_quarantaine,
       round(coalesce(rejetees.lignes_en_quarantaine, 0) / recues.lignes_recues, 5) AS taux_rejet,
       coalesce(corrigees.lignes_corrigees, 0) AS lignes_corrigees
FROM recues
JOIN acceptees USING (table_source)                -- la vérité terrain n'entre pas dans le rapport
LEFT JOIN rejetees USING (table_source)
LEFT JOIN corrigees USING (table_source)
ORDER BY recues.lignes_recues DESC;

-- Une ligne par règle : combien de rejets et quelle part du total.
CREATE VIEW v_qualite_regles AS
SELECT famille, code_regle, any_value(motif) AS exemple_de_motif, count(*) AS nb_lignes,
       round(count(*) / sum(count(*)) OVER (), 4) AS part_des_rejets
FROM quarantaine
WHERE table_source NOT LIKE 'verite.%'
GROUP BY famille, code_regle
ORDER BY nb_lignes DESC;

-- Une ligne par famille (doublons, métier, technique...).
CREATE VIEW v_qualite_familles AS
SELECT famille, count(*) AS nb_lignes, round(count(*) / sum(count(*)) OVER (), 4) AS part_des_rejets
FROM quarantaine
WHERE table_source NOT LIKE 'verite.%'
GROUP BY famille ORDER BY nb_lignes DESC;

-- Phrase de synthèse pour la présentation.
CREATE VIEW v_qualite_resume AS
WITH totaux AS (SELECT sum(lignes_recues) AS recues, sum(lignes_en_quarantaine) AS rejetees,
                       sum(lignes_corrigees) AS corrigees FROM v_qualite_tables),
     doublons AS (SELECT coalesce(sum(nb_lignes), 0) AS nb FROM v_qualite_familles WHERE famille = 'DOUBLON')
SELECT totaux.recues AS lignes_recues, totaux.rejetees AS lignes_en_quarantaine, totaux.corrigees AS lignes_corrigees,
       round(totaux.rejetees / totaux.recues, 5) AS taux_rejet,
       CASE WHEN totaux.rejetees = 0 THEN 0 ELSE round(doublons.nb / totaux.rejetees, 4) END AS part_doublons,
       printf('%s %% de lignes rejetées (%s sur %s), dont %s %% pour doublons ; %s lignes corrigées sans rejet.',
              replace(printf('%.2f', 100 * totaux.rejetees / totaux.recues), '.', ','),
              replace(format('{:,}', totaux.rejetees), ',', ' '), replace(format('{:,}', totaux.recues), ',', ' '),
              CASE WHEN totaux.rejetees = 0 THEN '0' ELSE printf('%.0f', 100 * doublons.nb / totaux.rejetees) END,
              replace(format('{:,}', totaux.corrigees), ',', ' ')) AS phrase
FROM totaux, doublons;
