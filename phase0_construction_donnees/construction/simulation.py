"""Simulation jour par jour d'une pharmacie.

Étape A, avant la boucle : on calcule la demande des clients pour chaque jour et chaque produit.
Étape B, la boucle : pour chaque jour ouvert, dans cet ordre :
  1. réceptions du jour (commandes livrées, unités gratuites, dotations) ;
  2. ventes, limitées au stock (la demande non servie est perdue) ;
  3. démarque (vol, casse, produits périmés) ;
  4. commandes, si le stock prévu passe sous le stock cible.
Un jour fermé : ni vente, ni livraison, ni commande.

Pour chaque produit, à tout moment :
  stock = stock initial + reçu + unités gratuites + dotations - vendu - démarque, et stock >= 0.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .calendrier import POIDS_JOUR_SEMAINE, facteur_saisonnier
from .referentiels import LIGNES_JOUR_POUR_UNE_UNITE_SEMAINE, VENTES_SEMAINE_MAXIMUM, VENTES_SEMAINE_MINIMUM
from .mises_en_avant import PlanningPharmacie
from .referentiels import LIGNES_JOUR_POUR_UNE_UNITE_SEMAINE, VENTES_SEMAINE_MAXIMUM, VENTES_SEMAINE_MINIMUM
from .referentiels import LIGNES_JOUR_POUR_UNE_UNITE_SEMAINE, VENTES_SEMAINE_MAXIMUM, VENTES_SEMAINE_MINIMUM
from .referentiels import LIGNES_JOUR_POUR_UNE_UNITE_SEMAINE, VENTES_SEMAINE_MAXIMUM, VENTES_SEMAINE_MINIMUM
from .referentiels import LIGNES_JOUR_POUR_UNE_UNITE_SEMAINE, VENTES_SEMAINE_MAXIMUM, VENTES_SEMAINE_MINIMUM

STATUT_COMPLETE = "COMPLETE"
STATUT_PARTIELLE = "PARTIELLE"
STATUT_RUPTURE = "RUPTURE_FOURNISSEUR"
MOTIFS_DEMARQUE = np.array(["VOL", "CASSE", "PERIME"])
# Le pharmacien prévoit un effet moyen pour ses mises en avant.
EFFET_PREVU_TETE_DE_GONDOLE = 1.8
EFFET_PREVU_VITRINE = 1.2
# En moyenne, 12 % des lignes de vente comptent une unité de plus.
UNITES_EN_PLUS_PAR_LIGNE = 0.12
# Nombre de jours ajoutés au calendrier pour les livraisons après la fin de période.
MARGE_LIVRAISON_JOURS = 60


@dataclass
class ProduitsPharmacie:
    """Caractéristiques des produits référencés par une pharmacie (un tableau par colonne)."""
    ventes_moyennes_jour: np.ndarray
    categories: np.ndarray
    unites_par_colis: np.ndarray
    rang_laboratoire: np.ndarray          # 0, 1, 2... dans la liste des laboratoires
    delai_laboratoire_jours: np.ndarray
    quantite_palier: np.ndarray           # 0 si pas d'offre d'unités gratuites
    unites_gratuites_par_palier: np.ndarray
    est_en_rupture: np.ndarray            # (jours, produits) : True si le labo ne livre pas


@dataclass
class ResultatPharmacie:
    """Tout ce que la simulation produit pour une pharmacie."""
    stock_initial: np.ndarray = None
    ventes: pd.DataFrame = None              # jour, rang_produit, nombre_lignes, quantite
    demarque: pd.DataFrame = None            # jour, rang_produit, quantite, motif
    commandes: pd.DataFrame = None           # une ligne par produit commandé
    dotations: pd.DataFrame = None           # jour, rang_produit, quantite, code_campagne
    manquants: pd.DataFrame = None           # jour, rang_produit, quantite : demande non servie, notée au comptoir
    inventaires: list = field(default_factory=list)          # (jour, stock de chaque produit)
    demande_perdue_par_mois: list = field(default_factory=list)  # (jour fin de mois, quantité perdue par produit)
    verite_diffusions: pd.DataFrame = None
    stock_cible_initial: np.ndarray = None
    code_fournisseur_habituel: np.ndarray = None


def calculer_effets_diffusions(planning: PlanningPharmacie, rang_du_produit: dict, nombre_jours: int,
                               nombre_produits: int, est_reguliere: bool) -> tuple[np.ndarray, np.ndarray]:
    """Renvoie deux tableaux (jours, produits) :
    - l'effet réel des diffusions sur la demande ;
    - l'effet prévu par le pharmacien, qu'il anticipe 14 jours avant.
    """
    effet_reel = np.ones((nombre_jours, nombre_produits))
    effet_prevu = np.ones((nombre_jours, nombre_produits))
    for diffusion in planning.diffusions:
        rang = rang_du_produit[diffusion.position_produit]
        debut, fin, effet = diffusion.jour_debut, diffusion.jour_fin, diffusion.effet_reel
        effet_jour = np.full(fin - debut + 1, effet)
        if not est_reguliere:
            # Montée en puissance : les 2 premiers jours, l'effet n'est pas complet.
            effet_jour[:2] = 1 + (effet - 1) * 0.6
            # Report d'achat : les clients ont déjà acheté, la demande baisse 7 jours.
            fin_creux = min(fin + 8, nombre_jours)
            creux = 0.85 if effet > 1.5 else 0.93
            effet_reel[fin + 1:fin_creux, rang] = np.minimum(effet_reel[fin + 1:fin_creux, rang], creux)
        # Si deux diffusions se chevauchent sur un produit, on garde l'effet le plus fort.
        effet_reel[debut:fin + 1, rang] = np.maximum(effet_reel[debut:fin + 1, rang], effet_jour)
        if est_reguliere:
            prevu = effet
        else:
            prevu = EFFET_PREVU_TETE_DE_GONDOLE if diffusion.type_emplacement == "TETE_DE_GONDOLE" else EFFET_PREVU_VITRINE
        debut_anticipation = max(0, debut - 14)
        effet_prevu[debut_anticipation:fin + 1, rang] = np.maximum(effet_prevu[debut_anticipation:fin + 1, rang], prevu)
    return effet_reel, effet_prevu


def simuler_pharmacie(produits: ProduitsPharmacie, facteur_volume: float, taille: str, est_reguliere: bool,
                      planning: PlanningPharmacie, positions_assortiment: np.ndarray, calendrier: pd.DataFrame,
                      nombre_jours: int, nombre_laboratoires: int, aleatoire: np.random.Generator) -> ResultatPharmacie:
    """Simule une pharmacie sur toute la période. Les produits sont repérés par leur rang dans l'assortiment."""
    nombre_produits = len(produits.ventes_moyennes_jour)
    rang_du_produit = {int(position): rang for rang, position in enumerate(positions_assortiment)}
    jours_semaine = calendrier.jour_semaine.to_numpy()
    jours_annee = calendrier.jour_annee.to_numpy()
    est_ouvert = calendrier.est_ouvert.to_numpy()
    est_fin_de_mois = calendrier.est_fin_de_mois.to_numpy()
    prochain_jour_ouvert = calendrier.prochain_jour_ouvert.to_numpy()

    # ------------------------------------------------------------------
    # Étape A : demande des clients.
    # ------------------------------------------------------------------
    if est_reguliere:
        demande_par_produit = produits.ventes_moyennes_jour.copy()
        croissance_annuelle = 0.0
        saison = np.ones((nombre_jours, nombre_produits))
        poids_jour = np.where(est_ouvert[:nombre_jours], 1.0, 0.0)
    else:
        # Chaque pharmacie a sa clientèle : on varie la demande de chaque produit.
        demande_petits_vendeurs = produits.ventes_moyennes_jour * facteur_volume * aleatoire.lognormal(0, 0.35, nombre_produits)
        # Gros vendeurs : variation plus faible, la moyenne reste entre 3 et 7 par semaine.
        # Les grandes pharmacies vendent un peu plus.
        variation_gros_vendeurs = facteur_volume ** 0.25 * aleatoire.lognormal(0, 0.12, nombre_produits)
        demande_gros_vendeurs = np.clip(produits.ventes_moyennes_jour * variation_gros_vendeurs,
                                        VENTES_SEMAINE_MINIMUM * LIGNES_JOUR_POUR_UNE_UNITE_SEMAINE,
                                        VENTES_SEMAINE_MAXIMUM * LIGNES_JOUR_POUR_UNE_UNITE_SEMAINE)
        est_gros_vendeur = produits.ventes_moyennes_jour >= VENTES_SEMAINE_MINIMUM * LIGNES_JOUR_POUR_UNE_UNITE_SEMAINE
        demande_par_produit = np.where(est_gros_vendeur, demande_gros_vendeurs, demande_petits_vendeurs)
        croissance_annuelle = aleatoire.normal(0.02, 0.04)
        saison = np.ones((nombre_jours, nombre_produits))
        for categorie in np.unique(produits.categories):
            colonnes = produits.categories == categorie
            saison[:, colonnes] = facteur_saisonnier(categorie, jours_annee[:nombre_jours])[:, None]
        poids_jour = POIDS_JOUR_SEMAINE[jours_semaine[:nombre_jours]] * est_ouvert[:nombre_jours]
    tendance = (1 + croissance_annuelle) ** (np.arange(nombre_jours) / 365.0)
    # Demande « normale », sans mise en avant (sert aussi à la vérité terrain).
    demande_de_base = demande_par_produit[None, :] * saison * tendance[:, None] * poids_jour[:, None]
    effet_reel, effet_prevu = calculer_effets_diffusions(planning, rang_du_produit, nombre_jours, nombre_produits,
                                                         est_reguliere)
    demande_attendue = demande_de_base * effet_reel

    if est_reguliere:
        # Demande sans hasard : on cumule et on vend une unité à chaque unité entière atteinte.
        cumul = np.floor(np.cumsum(demande_attendue, axis=0))
        demande_unites = np.diff(cumul, axis=0, prepend=0).astype(np.int64)
        demande_lignes = demande_unites.copy()
    else:
        # Loi de Poisson avec une variation en plus : les ventes réelles sont irrégulières.
        intensite = demande_attendue * aleatoire.gamma(2.0, 0.5, size=demande_attendue.shape)
        demande_lignes = aleatoire.poisson(intensite)
        # Un client prend parfois 2 unités du même produit.
        demande_unites = demande_lignes + aleatoire.poisson(UNITES_EN_PLUS_PAR_LIGNE * demande_lignes)

    # Prévision du pharmacien (sans le jour de la semaine, mais avec ses mises en avant).
    prevision_jour = demande_par_produit[None, :] * saison * tendance[:, None] * effet_prevu

    # ------------------------------------------------------------------
    # Politique de réapprovisionnement.
    # ------------------------------------------------------------------
    laboratoire = produits.rang_laboratoire
    if est_reguliere:
        jour_commande_labo = np.zeros(nombre_laboratoires, dtype=int)        # le lundi
        periode_semaines_labo = np.ones(nombre_laboratoires, dtype=int)
        decalage_semaine_labo = np.zeros(nombre_laboratoires, dtype=int)
    else:
        jour_commande_labo = aleatoire.integers(0, 5, nombre_laboratoires)
        # Les petites pharmacies commandent plus souvent toutes les 2 semaines.
        probabilite_quinzaine = {"petite": 0.6, "moyenne": 0.3, "grande": 0.1}[taille]
        periode_semaines_labo = np.where(aleatoire.random(nombre_laboratoires) < probabilite_quinzaine, 2, 1)
        decalage_semaine_labo = aleatoire.integers(0, 2, nombre_laboratoires)
    jours_entre_commandes = 7 * periode_semaines_labo[laboratoire]

    # Commande directe au labo si le besoin justifie au moins un quart de colis.
    # Sinon, commande au grossiste : à l'unité, livrée le lendemain.
    besoin_par_cycle = demande_par_produit * (jours_entre_commandes + produits.delai_laboratoire_jours)
    est_direct = besoin_par_cycle >= produits.unites_par_colis / 4.0
    colis = np.where(est_direct, produits.unites_par_colis, 1)
    delai_jours = np.where(est_direct, produits.delai_laboratoire_jours, 1)
    horizon_jours = np.where(est_direct, jours_entre_commandes + produits.delai_laboratoire_jours, 3)
    quantite_palier = np.where(est_direct, produits.quantite_palier, 0)
    unites_gratuites_par_palier = np.where(est_direct, produits.unites_gratuites_par_palier, 0)

    def calculer_stock_cible(prevision: np.ndarray) -> np.ndarray:
        """Stock visé = besoin sur l'horizon + stock de sécurité."""
        besoin = prevision * horizon_jours
        return np.maximum(1, np.ceil(besoin + 1.3 * np.sqrt(besoin))).astype(np.int64)

    # ------------------------------------------------------------------
    # État initial.
    # ------------------------------------------------------------------
    stock_cible_initial = calculer_stock_cible(prevision_jour[0])
    if est_reguliere:
        stock = stock_cible_initial.copy()
    else:
        stock = np.round(stock_cible_initial * aleatoire.uniform(0.6, 1.3, nombre_produits)).astype(np.int64)
    resultat = ResultatPharmacie(stock_initial=stock.copy(), stock_cible_initial=stock_cible_initial)
    resultat.code_fournisseur_habituel = np.where(est_direct, laboratoire, -1)

    jours_avec_marge = nombre_jours + MARGE_LIVRAISON_JOURS
    quantite_attendue = np.zeros((jours_avec_marge, nombre_produits), dtype=np.int64)  # ce que le pharmacien attend
    quantite_recue = np.zeros((jours_avec_marge, nombre_produits), dtype=np.int64)     # ce qui arrive vraiment
    quantite_en_commande = np.zeros(nombre_produits, dtype=np.int64)
    dernier_jour_manquant = np.full(nombre_produits, -99)

    # Dotations : elles arrivent le premier jour ouvert à partir de la date prévue.
    dotations = pd.DataFrame([
        {"jour": int(prochain_jour_ouvert[dotation.jour]), "rang_produit": rang_du_produit[dotation.position_produit],
         "quantite": dotation.quantite, "code_campagne": dotation.code_campagne}
        for dotation in planning.dotations], columns=["jour", "rang_produit", "quantite", "code_campagne"])
    dotations = dotations[dotations.jour < nombre_jours].sort_values("jour", kind="stable").reset_index(drop=True)
    quantite_dotation = np.zeros((nombre_jours, nombre_produits), dtype=np.int64)
    np.add.at(quantite_dotation, (dotations.jour.to_numpy(dtype=np.int64), dotations.rang_produit.to_numpy(dtype=np.int64)),
              dotations.quantite.to_numpy(dtype=np.int64))
    resultat.dotations = dotations

    ventes_jour_produit = np.zeros((nombre_jours, nombre_produits), dtype=np.int64)
    demande_perdue_jour_produit = np.zeros((nombre_jours, nombre_produits), dtype=np.int64)
    morceaux_demarque, morceaux_commandes = [], []

    # ------------------------------------------------------------------
    # Étape B : la boucle jour par jour.
    # ------------------------------------------------------------------
    for jour in range(nombre_jours):
        if est_ouvert[jour]:
            # 1) Réceptions.
            stock += quantite_recue[jour] + quantite_dotation[jour]
            quantite_en_commande -= quantite_attendue[jour]

            # 2) Ventes : on ne vend pas plus que le stock.
            quantite_vendue = np.minimum(demande_unites[jour], stock)
            stock -= quantite_vendue
            ventes_jour_produit[jour] = quantite_vendue
            demande_perdue_jour_produit[jour] = demande_unites[jour] - quantite_vendue

            # 3) Démarque : rare, plus fréquente pour les produits qui tournent.
            if not est_reguliere:
                probabilite_demarque = np.clip(0.006 * demande_de_base[jour], 0, 0.05) * (stock > 0)
                rangs_demarque = np.flatnonzero(aleatoire.random(nombre_produits) < probabilite_demarque)
                if len(rangs_demarque):
                    stock[rangs_demarque] -= 1
                    morceaux_demarque.append(pd.DataFrame({
                        "jour": jour, "rang_produit": rangs_demarque, "quantite": 1,
                        "motif": MOTIFS_DEMARQUE[aleatoire.choice(3, size=len(rangs_demarque), p=[0.5, 0.25, 0.25])]}))

            # 4) Commandes.
            numero_semaine = jour // 7
            jour_de_commande_labo = ((jour_commande_labo == jours_semaine[jour])
                                     & ((numero_semaine + decalage_semaine_labo) % periode_semaines_labo == 0))
            # Grossiste : chaque jour ouvert, sauf juste après un manquant.
            peut_commander_grossiste = jour - dernier_jour_manquant >= 3
            peut_commander = np.where(est_direct, jour_de_commande_labo[laboratoire], peut_commander_grossiste)
            stock_cible = calculer_stock_cible(prevision_jour[jour])
            a_commander = peut_commander & (stock + quantite_en_commande < stock_cible)
            rangs = np.flatnonzero(a_commander)
            if len(rangs):
                manque = stock_cible[rangs] - stock[rangs] - quantite_en_commande[rangs]
                quantite_commandee = (np.ceil(manque / colis[rangs]) * colis[rangs]).astype(np.int64)
                jour_livraison = prochain_jour_ouvert[jour + delai_jours[rangs]]
                en_rupture = produits.est_en_rupture[jour, rangs]
                quantite_livree = np.where(en_rupture, 0, quantite_commandee)
                statut = np.where(en_rupture, STATUT_RUPTURE, STATUT_COMPLETE).astype(object)
                if not est_reguliere:
                    # Livraison partielle occasionnelle en direct labo.
                    est_partielle = (~en_rupture) & est_direct[rangs] & (aleatoire.random(len(rangs)) < 0.015)
                    part_livree = aleatoire.uniform(0.3, 0.9, len(rangs))
                    quantite_livree = np.where(est_partielle, np.floor(quantite_commandee * part_livree).astype(np.int64),
                                               quantite_livree)
                    statut = np.where(est_partielle, STATUT_PARTIELLE, statut)
                palier = quantite_palier[rangs]
                palier_sans_zero = np.maximum(palier, 1)
                unites_gratuites_prevues = np.where(palier > 0, quantite_commandee // palier_sans_zero
                                                    * unites_gratuites_par_palier[rangs], 0)
                unites_gratuites_livrees = np.where(palier > 0, quantite_livree // palier_sans_zero
                                                    * unites_gratuites_par_palier[rangs], 0)
                quantite_en_commande[rangs] += quantite_commandee
                np.add.at(quantite_attendue, (jour_livraison, rangs), quantite_commandee)
                np.add.at(quantite_recue, (jour_livraison, rangs), quantite_livree + unites_gratuites_livrees)
                dernier_jour_manquant[rangs[en_rupture]] = jour
                morceaux_commandes.append(pd.DataFrame({
                    "jour": jour, "rang_produit": rangs, "rang_fournisseur": resultat.code_fournisseur_habituel[rangs],
                    "quantite_commandee": quantite_commandee, "unites_gratuites_prevues": unites_gratuites_prevues,
                    "quantite_livree": quantite_livree, "unites_gratuites_livrees": unites_gratuites_livrees,
                    "jour_livraison": jour_livraison, "statut": statut}))

        if stock.min() < 0:
            raise RuntimeError("stock négatif : erreur dans la simulation")
        if est_fin_de_mois[jour] or jour == nombre_jours - 1:
            resultat.inventaires.append((jour, stock.copy()))
            debut_mois = jour - calendrier.date.iat[jour].day + 1
            resultat.demande_perdue_par_mois.append(
                (jour, demande_perdue_jour_produit[max(0, debut_mois):jour + 1].sum(axis=0)))

    # Manquants : le comptoir note chaque unité demandée mais pas servie (stock vide).
    jours_manquant, rangs_manquant = np.nonzero(demande_perdue_jour_produit)
    resultat.manquants = pd.DataFrame({"jour": jours_manquant, "rang_produit": rangs_manquant,
                                       "quantite": demande_perdue_jour_produit[jours_manquant, rangs_manquant]})

    # Ventes : une ligne par jour et par produit vendu.
    jours_vente, rangs_vente = np.nonzero(ventes_jour_produit)
    quantites = ventes_jour_produit[jours_vente, rangs_vente]
    nombre_lignes = np.clip(demande_lignes[jours_vente, rangs_vente], 1, quantites)
    resultat.ventes = pd.DataFrame({"jour": jours_vente, "rang_produit": rangs_vente,
                                    "nombre_lignes": nombre_lignes, "quantite": quantites})
    colonnes_demarque = ["jour", "rang_produit", "quantite", "motif"]
    resultat.demarque = (pd.concat(morceaux_demarque, ignore_index=True) if morceaux_demarque
                         else pd.DataFrame(columns=colonnes_demarque))
    colonnes_commandes = ["jour", "rang_produit", "rang_fournisseur", "quantite_commandee", "unites_gratuites_prevues",
                          "quantite_livree", "unites_gratuites_livrees", "jour_livraison", "statut"]
    resultat.commandes = (pd.concat(morceaux_commandes, ignore_index=True) if morceaux_commandes
                          else pd.DataFrame(columns=colonnes_commandes))
    # La vérité terrain est exprimée en unités, comme les ventes.
    unites_par_ligne = 1.0 if est_reguliere else 1.0 + UNITES_EN_PLUS_PAR_LIGNE
    resultat.verite_diffusions = mesurer_diffusions(planning, rang_du_produit, demande_de_base * unites_par_ligne,
                                                    effet_reel, ventes_jour_produit, demande_perdue_jour_produit,
                                                    nombre_jours)
    return resultat


def mesurer_diffusions(planning: PlanningPharmacie, rang_du_produit: dict, demande_de_base: np.ndarray,
                       effet_reel: np.ndarray, ventes: np.ndarray, demande_perdue: np.ndarray,
                       nombre_jours: int) -> pd.DataFrame:
    """Vérité terrain de chaque diffusion : ce qu'on aurait vendu sans elle, et ce qu'elle a apporté."""
    lignes = []
    for diffusion in planning.diffusions:
        rang = rang_du_produit[diffusion.position_produit]
        periode = slice(diffusion.jour_debut, diffusion.jour_fin + 1)
        apres = slice(diffusion.jour_fin + 1, min(diffusion.jour_fin + 8, nombre_jours))
        base_pendant = demande_de_base[periode, rang]
        base_apres = demande_de_base[apres, rang]
        lignes.append({
            "demande_sans_diffusion": round(float(base_pendant.sum()), 2),
            "demande_supplementaire_attendue": round(float((base_pendant * (effet_reel[periode, rang] - 1)).sum()), 2),
            "baisse_attendue_semaine_suivante": round(float((base_apres * np.clip(1 - effet_reel[apres, rang], 0, None)).sum()), 2),
            "quantite_vendue_pendant": int(ventes[periode, rang].sum()),
            "demande_perdue_pendant": int(demande_perdue[periode, rang].sum()),
        })
    return pd.DataFrame(lignes, columns=["demande_sans_diffusion", "demande_supplementaire_attendue",
                                         "baisse_attendue_semaine_suivante", "quantite_vendue_pendant",
                                         "demande_perdue_pendant"])
