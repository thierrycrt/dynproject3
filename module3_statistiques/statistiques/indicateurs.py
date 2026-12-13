"""Calcul des statistiques descriptives à partir de la base DuckDB du module 2.

Chaque fonction exécute une requête SQL et renvoie un tableau pandas.
La base est toujours ouverte en lecture seule : ce module ne modifie aucune donnée.
Par défaut, la pharmacie test PH0000 est exclue : ses données artificielles fausseraient les moyennes.
"""
from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

# Sous-requête réutilisée : les pharmacies prises en compte dans les statistiques.
PHARMACIES_ANALYSEES = "(SELECT code_pharmacie FROM pharmacies WHERE NOT est_pharmacie_test OR $inclure_test)"


class Indicateurs:
    """Regroupe les requêtes statistiques sur une base DuckDB ouverte en lecture seule."""

    def __init__(self, chemin_base: Path, inclure_pharmacie_test: bool = False):
        self.connexion = duckdb.connect(str(chemin_base), read_only=True)
        self.parametres = {"inclure_test": inclure_pharmacie_test}

    def fermer(self) -> None:
        self.connexion.close()

    def _requete(self, sql: str) -> pd.DataFrame:
        # Les paramètres sont passés à DuckDB, jamais collés dans le texte SQL.
        parametres_utiles = {nom: valeur for nom, valeur in self.parametres.items() if f"${nom}" in sql}
        return self.connexion.execute(sql, parametres_utiles).df()

    # ------------------------------------------------------------------ vue d'ensemble
    def synthese(self) -> pd.DataFrame:
        """Chiffres clés du réseau sur toute la période."""
        return self._requete(f"""
            SELECT min(date_vente) AS premier_jour,
                   max(date_vente) AS dernier_jour,
                   count(DISTINCT code_pharmacie) AS nb_pharmacies,
                   count(*) AS nb_tickets,
                   sum(nb_articles) AS nb_articles_vendus,
                   sum(montant_ttc) AS ca_ttc,
                   round(avg(montant_ttc), 2) AS panier_moyen_ttc,
                   round(avg(nb_articles), 2) AS articles_par_ticket,
                   round(sum(remise_ttc) / sum(montant_ttc + remise_ttc), 4) AS taux_remise
            FROM ventes_entetes
            WHERE code_pharmacie IN {PHARMACIES_ANALYSEES}""")

    # ------------------------------------------------------------------ ventes dans le temps
    def ca_mensuel(self) -> pd.DataFrame:
        """Chiffre d'affaires et nombre de tickets du réseau, mois par mois."""
        return self._requete(f"""
            SELECT date_trunc('month', date_vente)::DATE AS mois,
                   sum(montant_ttc) AS ca_ttc,
                   count(*) AS nb_tickets
            FROM ventes_entetes
            WHERE code_pharmacie IN {PHARMACIES_ANALYSEES}
            GROUP BY mois ORDER BY mois""")

    def ventes_par_jour_de_semaine(self) -> pd.DataFrame:
        """CA moyen d'un jour d'ouverture, selon le jour de la semaine."""
        return self._requete(f"""
            WITH ca_par_jour AS (
                SELECT code_pharmacie, date_vente, sum(montant_ttc) AS ca_ttc
                FROM ventes_entetes
                WHERE code_pharmacie IN {PHARMACIES_ANALYSEES}
                GROUP BY ALL)
            SELECT isodow(date_vente) AS numero_jour,
                   dayname(date_vente) AS jour,
                   round(avg(ca_ttc), 2) AS ca_moyen_par_pharmacie
            FROM ca_par_jour
            GROUP BY ALL ORDER BY numero_jour""")

    def tickets_par_heure(self) -> pd.DataFrame:
        """Répartition des tickets selon l'heure de passage en caisse."""
        return self._requete(f"""
            SELECT hour(heure_vente) AS heure,
                   count(*) AS nb_tickets,
                   round(count(*) / sum(count(*)) OVER (), 4) AS part_tickets
            FROM ventes_entetes
            WHERE code_pharmacie IN {PHARMACIES_ANALYSEES}
            GROUP BY heure ORDER BY heure""")

    # ------------------------------------------------------------------ pharmacies
    def pharmacies(self) -> pd.DataFrame:
        """CA annuel moyen, panier moyen et taille de chaque pharmacie."""
        return self._requete(f"""
            WITH ventes AS (
                SELECT code_pharmacie,
                       sum(montant_ttc) AS ca_ttc,
                       count(*) AS nb_tickets,
                       avg(montant_ttc) AS panier_moyen_ttc,
                       (max(date_vente) - min(date_vente) + 1) / 365.25 AS nb_annees
                FROM ventes_entetes
                GROUP BY code_pharmacie)
            SELECT p.code_pharmacie, p.nom, p.ville, p.taille, p.typologie, p.nb_tetes_gondole,
                   round(v.ca_ttc / v.nb_annees, 0) AS ca_annuel_ttc,
                   round(v.nb_tickets / v.nb_annees, 0) AS tickets_par_an,
                   round(v.panier_moyen_ttc, 2) AS panier_moyen_ttc
            FROM pharmacies p JOIN ventes v USING (code_pharmacie)
            WHERE p.code_pharmacie IN {PHARMACIES_ANALYSEES}
            ORDER BY ca_annuel_ttc DESC""")

    def pharmacies_par_taille(self) -> pd.DataFrame:
        """Moyennes par taille de pharmacie (petite, moyenne, grande)."""
        tableau = self.pharmacies()
        resume = (tableau.groupby("taille")
                  .agg(nb_pharmacies=("code_pharmacie", "count"),
                       ca_annuel_moyen_ttc=("ca_annuel_ttc", "mean"),
                       ca_annuel_min_ttc=("ca_annuel_ttc", "min"),
                       ca_annuel_max_ttc=("ca_annuel_ttc", "max"),
                       panier_moyen_ttc=("panier_moyen_ttc", "mean"))
                  .round(0).reset_index())
        ordre_des_tailles = {"petite": 0, "moyenne": 1, "grande": 2}
        return resume.sort_values("taille", key=lambda colonne: colonne.map(ordre_des_tailles)).reset_index(drop=True)

    # ------------------------------------------------------------------ produits
    def ca_par_categorie(self) -> pd.DataFrame:
        """CA, quantités et part du CA de chaque catégorie de produits."""
        return self._requete(f"""
            SELECT categorie,
                   sum(montant_ttc) AS ca_ttc,
                   sum(quantite) AS quantite,
                   round(sum(montant_ttc) / sum(sum(montant_ttc)) OVER (), 4) AS part_ca,
                   round(sum(montant_ttc) / sum(quantite), 2) AS prix_moyen_ttc
            FROM v_lignes_vente
            WHERE code_pharmacie IN {PHARMACIES_ANALYSEES}
            GROUP BY categorie ORDER BY ca_ttc DESC""")

    def top_produits(self, nombre: int = 15) -> pd.DataFrame:
        """Les produits qui génèrent le plus de chiffre d'affaires."""
        if not 1 <= int(nombre) <= 500:
            raise ValueError("nombre doit être entre 1 et 500")
        self.parametres["nombre"] = int(nombre)
        return self._requete(f"""
            SELECT l.code_produit, p.libelle, p.categorie, p.marque,
                   sum(l.quantite) AS quantite, sum(l.montant_ttc) AS ca_ttc
            FROM v_lignes_vente l JOIN produits p USING (code_produit)
            WHERE l.code_pharmacie IN {PHARMACIES_ANALYSEES}
            GROUP BY ALL ORDER BY ca_ttc DESC LIMIT $nombre""")

    def classes_abc(self) -> pd.DataFrame:
        """Classement ABC (loi de Pareto) des produits selon leur CA.

        Classe A : produits qui font les 80 premiers % du CA.
        Classe B : les 15 % suivants. Classe C : les 5 % restants.
        """
        return self._requete(f"""
            WITH ca_produit AS (
                SELECT code_produit, sum(montant_ttc) AS ca_ttc
                FROM v_lignes_vente
                WHERE code_pharmacie IN {PHARMACIES_ANALYSEES}
                GROUP BY code_produit),
            cumul AS (
                SELECT *,
                       sum(ca_ttc) OVER (ORDER BY ca_ttc DESC, code_produit) / sum(ca_ttc) OVER () AS part_cumulee,
                       row_number() OVER (ORDER BY ca_ttc DESC, code_produit) AS rang
                FROM ca_produit)
            SELECT code_produit, ca_ttc, rang, round(part_cumulee, 6) AS part_cumulee,
                   CASE WHEN part_cumulee - ca_ttc / sum(ca_ttc) OVER () < 0.80 THEN 'A'
                        WHEN part_cumulee - ca_ttc / sum(ca_ttc) OVER () < 0.95 THEN 'B'
                        ELSE 'C' END AS classe
            FROM cumul ORDER BY rang""")

    def resume_abc(self) -> pd.DataFrame:
        """Nombre de produits et part du CA de chaque classe ABC."""
        produits = self.classes_abc()
        resume = produits.groupby("classe").agg(nb_produits=("code_produit", "count"), ca_ttc=("ca_ttc", "sum"))
        resume["part_produits"] = (resume.nb_produits / resume.nb_produits.sum()).round(4)
        resume["part_ca"] = (resume.ca_ttc / resume.ca_ttc.sum()).round(4)
        return resume.reset_index()

    def saisonnalite_categories(self) -> pd.DataFrame:
        """Indice de saisonnalité : ventes du mois / ventes mensuelles moyennes de la catégorie (1 = mois moyen)."""
        return self._requete(f"""
            WITH par_mois AS (
                SELECT categorie, month(date_vente) AS mois, sum(quantite) AS quantite
                FROM v_lignes_vente
                WHERE code_pharmacie IN {PHARMACIES_ANALYSEES}
                GROUP BY ALL)
            SELECT categorie, mois,
                   round(quantite / avg(quantite) OVER (PARTITION BY categorie), 3) AS indice_saisonnier
            FROM par_mois ORDER BY categorie, mois""")

    # ------------------------------------------------------------------ stocks
    def stocks(self) -> pd.DataFrame:
        """Stock moyen valorisé, couverture en jours et part des références à zéro, par pharmacie."""
        return self._requete(f"""
            WITH stock_fin_de_mois AS (
                SELECT i.code_pharmacie, i.date_inventaire,
                       sum(i.stock) AS unites_en_stock,
                       sum(i.stock * p.prix_achat_ht) AS valeur_stock_ht,
                       avg(CASE WHEN i.stock = 0 THEN 1 ELSE 0 END) AS part_references_a_zero
                FROM inventaires i JOIN produits p USING (code_produit)
                WHERE i.code_pharmacie IN {PHARMACIES_ANALYSEES}
                  AND i.date_inventaire > (SELECT min(date_inventaire) FROM inventaires)
                GROUP BY ALL),
            ventes AS (
                SELECT code_pharmacie, sum(quantite) / count(DISTINCT date_vente) AS unites_vendues_par_jour
                FROM v_lignes_vente GROUP BY code_pharmacie)
            SELECT s.code_pharmacie,
                   round(avg(s.unites_en_stock), 0) AS stock_moyen_unites,
                   round(avg(s.valeur_stock_ht), 0) AS stock_moyen_valeur_ht,
                   round(avg(s.unites_en_stock) / any_value(v.unites_vendues_par_jour), 1) AS couverture_jours,
                   round(avg(s.part_references_a_zero), 4) AS part_references_a_zero
            FROM stock_fin_de_mois s JOIN ventes v USING (code_pharmacie)
            GROUP BY s.code_pharmacie ORDER BY s.code_pharmacie""")

    def demarque(self) -> pd.DataFrame:
        """Démarque (vol, casse, périmés) en unités et en % des unités vendues."""
        return self._requete(f"""
            WITH demarque AS (
                SELECT reference AS motif, -sum(quantite) AS unites
                FROM mouvements_stock
                WHERE type_mouvement = 'DEMARQUE' AND code_pharmacie IN {PHARMACIES_ANALYSEES}
                GROUP BY motif),
            ventes AS (
                SELECT -sum(quantite) AS unites_vendues
                FROM mouvements_stock
                WHERE type_mouvement = 'VENTE' AND code_pharmacie IN {PHARMACIES_ANALYSEES})
            SELECT motif, unites, round(unites / unites_vendues, 5) AS part_des_ventes
            FROM demarque, ventes ORDER BY unites DESC""")

    # ------------------------------------------------------------------ achats
    def fournisseurs(self) -> pd.DataFrame:
        """Taux de service, manquants, unités gratuites et délai réel de livraison par fournisseur."""
        return self._requete(f"""
            SELECT e.code_fournisseur, f.raison_sociale, f.type_fournisseur,
                   count(*) AS nb_lignes_recues,
                   sum(l.qte_commandee) AS qte_commandee,
                   sum(l.qte_recue) AS qte_recue,
                   round(sum(l.qte_recue) / sum(l.qte_commandee), 4) AS taux_service,
                   count(*) FILTER (WHERE l.motif_ecart = 'RUPTURE_FOURNISSEUR') AS nb_manquants,
                   sum(l.qte_ug) AS unites_gratuites,
                   round(sum(l.qte_ug) / nullif(sum(l.qte_recue), 0), 4) AS part_gratuite,
                   round(avg(e.date_reception - c.date_commande), 1) AS delai_moyen_jours
            FROM receptions_lignes l
            JOIN receptions_entetes e USING (num_reception)
            JOIN commandes_entetes c ON c.num_commande = e.num_commande
            JOIN fournisseurs f ON f.code_fournisseur = e.code_fournisseur
            WHERE e.type_reception = 'COMMANDE' AND e.code_pharmacie IN {PHARMACIES_ANALYSEES}
            GROUP BY ALL ORDER BY taux_service""")

    def produits_gratuits(self) -> pd.DataFrame:
        """Unités gratuites reçues : liées aux commandes (UG) ou envoyées par les labos (dotations)."""
        return self._requete(f"""
            SELECT CASE WHEN e.type_reception = 'COMMANDE' THEN 'Unités gratuites sur commande'
                        ELSE 'Dotations gratuites des laboratoires' END AS origine,
                   sum(l.qte_ug) AS unites,
                   round(sum(l.qte_ug * p.prix_achat_ht), 2) AS valeur_achat_ht
            FROM receptions_lignes l
            JOIN receptions_entetes e USING (num_reception)
            JOIN produits p USING (code_produit)
            WHERE l.qte_ug > 0 AND e.code_pharmacie IN {PHARMACIES_ANALYSEES}
            GROUP BY ALL ORDER BY unites DESC""")

    # ------------------------------------------------------------------ têtes de gondole
    def diffusions(self) -> pd.DataFrame:
        """Nombre et durée des diffusions par type d'emplacement."""
        return self._requete(f"""
            SELECT type_emplacement,
                   count(*) AS nb_diffusions,
                   count(DISTINCT code_produit) AS nb_produits_differents,
                   round(avg(date_fin - date_debut + 1), 1) AS duree_moyenne_jours,
                   round(avg(CASE WHEN id_campagne IS NULL THEN 0 ELSE 1 END), 3) AS part_campagnes_nationales
            FROM diffusions
            WHERE code_pharmacie IN {PHARMACIES_ANALYSEES}
            GROUP BY type_emplacement""")

    def ventes_pendant_et_hors_diffusion(self) -> pd.DataFrame:
        """Ventes moyennes par jour d'ouverture d'un produit diffusé, pendant et hors diffusion.

        Attention : c'est une simple comparaison, pas un effet causal.
        Les produits mis en tête de gondole sont souvent déjà de saison et populaires.
        L'effet réel sera estimé par l'analyse contrefactuelle du module 4.
        """
        return self._requete(f"""
            WITH produits_diffuses AS (
                SELECT DISTINCT code_pharmacie, code_produit FROM diffusions
                WHERE code_pharmacie IN {PHARMACIES_ANALYSEES}),
            jours AS (
                SELECT j.code_pharmacie, pd.code_produit, j.jour,
                       coalesce(d.en_tete_gondole, false) AS en_tete_gondole,
                       coalesce(d.en_vitrine, false) AS en_vitrine,
                       coalesce(v.quantite, 0) AS quantite
                FROM v_jours_ouverts j
                JOIN produits_diffuses pd USING (code_pharmacie)
                LEFT JOIN v_diffusion_jour d
                       ON d.code_pharmacie = j.code_pharmacie AND d.code_produit = pd.code_produit AND d.jour = j.jour
                LEFT JOIN v_ventes_jour v
                       ON v.code_pharmacie = j.code_pharmacie AND v.code_produit = pd.code_produit
                      AND v.date_vente = j.jour)
            SELECT CASE WHEN en_tete_gondole THEN 'Pendant une tête de gondole'
                        WHEN en_vitrine THEN 'Pendant une vitrine'
                        ELSE 'Hors diffusion' END AS periode,
                   count(*) AS nb_jours_produit,
                   round(avg(quantite), 4) AS ventes_moyennes_par_jour
            FROM jours GROUP BY periode ORDER BY ventes_moyennes_par_jour""")
