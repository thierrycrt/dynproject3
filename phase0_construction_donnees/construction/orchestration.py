"""Enchaînement de la construction : référentiels, mises en avant, simulation, fichiers."""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import referentiels
from .calendrier import construire_calendrier
from .ecriture import EcrivainCsv
from .mises_en_avant import construire_campagnes, planning_selon_pharmacie
from .parametres import Parametres
from .simulation import MARGE_LIVRAISON_JOURS, STATUT_PARTIELLE, STATUT_RUPTURE, ProduitsPharmacie, simuler_pharmacie
from .tickets import construire_tickets

# Le grossiste facture un peu plus cher que le laboratoire.
SURCOUT_GROSSISTE = 1.05


def creer_generateurs_aleatoires(graine: int, nombre: int) -> list[np.random.Generator]:
    """Crée des générateurs indépendants à partir d'une seule graine (résultats reproductibles)."""
    return [np.random.default_rng(graine_fille) for graine_fille in np.random.SeedSequence(graine).spawn(nombre)]


def construire_jeu_de_donnees(parametres: Parametres, dossier_sortie: Path, afficher=print) -> dict:
    """Construit tout le jeu de données et renvoie un résumé."""
    heure_depart = time.time()
    ecrivain = EcrivainCsv(dossier_sortie)
    nombre_jours = parametres.nombre_jours

    # ------------------------------------------------------------------
    # 1) Calendrier et référentiels.
    # ------------------------------------------------------------------
    calendrier = construire_calendrier(parametres.date_debut, nombre_jours + MARGE_LIVRAISON_JOURS)
    dates = calendrier.date
    alea_referentiels, alea_campagnes, alea_tarifs = creer_generateurs_aleatoires(parametres.graine_aleatoire, 3)
    fournisseurs = referentiels.construire_fournisseurs()
    produits = referentiels.construire_produits(parametres, alea_referentiels)
    pharmacies = referentiels.construire_pharmacies(parametres, alea_referentiels)
    emplacements = referentiels.construire_emplacements(pharmacies)
    assortiments = referentiels.choisir_assortiments(len(pharmacies), produits, parametres, alea_referentiels)
    conditions = referentiels.construire_conditions_unites_gratuites(produits, parametres, alea_referentiels)
    ruptures = referentiels.construire_ruptures_fournisseurs(produits, parametres, alea_referentiels)
    annees = sorted({date.year for date in dates[:nombre_jours]})
    tarifs = referentiels.construire_tarifs(pharmacies, produits, assortiments, annees, alea_tarifs)
    campagnes = construire_campagnes(produits, parametres, alea_campagnes)
    afficher(f"Référentiels : {len(pharmacies)} pharmacies, {len(produits)} produits, {len(campagnes)} campagnes")

    ecrivain.ecrire("referentiels", "fournisseurs", fournisseurs)
    ecrivain.ecrire("referentiels", "produits", produits)
    ecrivain.ecrire("referentiels", "pharmacies", pharmacies)
    ecrivain.ecrire("referentiels", "emplacements", emplacements)
    ecrivain.ecrire("referentiels", "tarifs_vente", tarifs)
    ecrivain.ecrire("referentiels", "conditions_unites_gratuites", conditions)
    ecrivain.ecrire("achats", "ruptures_fournisseurs", ruptures)
    ecrivain.ecrire("marketing", "campagnes", campagnes)

    # ------------------------------------------------------------------
    # 2) Tableaux communs à toutes les pharmacies.
    # ------------------------------------------------------------------
    codes_laboratoires = [code for code, _nom, _delai, _marques in referentiels.LABORATOIRES]
    delai_par_laboratoire = np.array([delai for _code, _nom, delai, _marques in referentiels.LABORATOIRES])
    rang_laboratoire = produits.code_laboratoire.map({code: rang for rang, code in enumerate(codes_laboratoires)}).to_numpy()
    offres = produits[["code_produit"]].merge(conditions, on="code_produit", how="left")
    quantite_palier = offres.quantite_palier.fillna(0).astype(np.int64).to_numpy()
    unites_gratuites_par_palier = offres.unites_gratuites_par_palier.fillna(0).astype(np.int64).to_numpy()
    # Rupture : tableau (jours, produits) à True quand le laboratoire ne livre pas.
    rupture_jour_produit = np.zeros((nombre_jours, len(produits)), dtype=bool)
    position_du_code = {code: position for position, code in enumerate(produits.code_produit)}
    for rupture in ruptures.itertuples():
        jour_debut = (rupture.date_debut - parametres.date_debut).days
        jour_fin = (rupture.date_fin - parametres.date_debut).days
        rupture_jour_produit[jour_debut:jour_fin + 1, position_du_code[rupture.code_produit]] = True
    codes_produits = produits.code_produit.to_numpy()
    prix_achat_ht = produits.prix_achat_ht.to_numpy()

    # ------------------------------------------------------------------
    # 3) Simulation, une pharmacie après l'autre.
    # ------------------------------------------------------------------
    generateurs_pharmacies = creer_generateurs_aleatoires(parametres.graine_aleatoire + 1, len(pharmacies))
    totaux = {"tickets": 0, "lignes_tickets": 0, "lignes_commande": 0, "diffusions": 0, "manquants": 0}
    for pharmacie, positions, aleatoire in zip(pharmacies.itertuples(), assortiments, generateurs_pharmacies):
        est_reguliere = bool(pharmacie.est_pharmacie_test)
        planning = planning_selon_pharmacie(pharmacie, emplacements, positions, produits, campagnes, parametres, aleatoire)
        produits_pharmacie = ProduitsPharmacie(
            ventes_moyennes_jour=produits.ventes_moyennes_jour.to_numpy()[positions],
            categories=produits.categorie.to_numpy()[positions],
            unites_par_colis=produits.unites_par_colis.to_numpy()[positions],
            rang_laboratoire=rang_laboratoire[positions],
            delai_laboratoire_jours=delai_par_laboratoire[rang_laboratoire[positions]],
            quantite_palier=quantite_palier[positions],
            unites_gratuites_par_palier=unites_gratuites_par_palier[positions],
            est_en_rupture=rupture_jour_produit[:, positions],
        )
        resultat = simuler_pharmacie(produits_pharmacie, pharmacie.facteur_volume, pharmacie.taille, est_reguliere,
                                     planning, positions, calendrier, nombre_jours, len(codes_laboratoires), aleatoire)
        codes_assortiment = codes_produits[positions]
        code_pharmacie = pharmacie.code_pharmacie

        # Assortiment de la pharmacie.
        fournisseur_habituel = np.where(resultat.code_fournisseur_habituel >= 0,
                                        np.array(codes_laboratoires)[np.maximum(resultat.code_fournisseur_habituel, 0)],
                                        pharmacie.code_grossiste_principal)
        ecrivain.ecrire("referentiels", "assortiment", pd.DataFrame({
            "code_pharmacie": code_pharmacie, "code_produit": codes_assortiment,
            "code_fournisseur_habituel": fournisseur_habituel, "stock_cible_initial": resultat.stock_cible_initial}))

        # Ventes : tickets et lignes, un fichier par mois.
        tarifs_pharmacie = tarifs[tarifs.code_pharmacie == code_pharmacie]
        prix_par_annee = {annee: tarifs_pharmacie[tarifs_pharmacie.annee == annee].set_index("code_produit")
                          .prix_vente_ttc.reindex(codes_assortiment).to_numpy() for annee in annees}
        tickets, lignes_tickets = construire_tickets(resultat.ventes, code_pharmacie, codes_assortiment, prix_par_annee,
                                                     dates, est_reguliere, aleatoire)
        ecrivain.ecrire_par_mois("ventes", "tickets", tickets, "date_vente")
        ecrivain.ecrire_par_mois("ventes", "lignes_tickets", lignes_tickets.assign(code_pharmacie=code_pharmacie),
                                 "date_vente")
        # Manquants : demandes non servies notées au comptoir, un fichier par mois.
        manquants = resultat.manquants
        ecrivain.ecrire_par_mois("ventes", "manquants", pd.DataFrame({
            "code_pharmacie": code_pharmacie,
            "date_manquant": dates.iloc[manquants.jour.to_numpy(dtype=np.int64)].to_numpy(),
            "code_produit": codes_assortiment[manquants.rang_produit.to_numpy(dtype=np.int64)],
            "quantite_non_servie": manquants.quantite.to_numpy()}), "date_manquant")
        totaux["tickets"] += len(tickets)
        totaux["lignes_tickets"] += len(lignes_tickets)
        totaux["manquants"] += len(manquants)

        # Achats : commandes, lignes de commande, réceptions.
        ecrire_achats(ecrivain, resultat.commandes, code_pharmacie, pharmacie.code_grossiste_principal, codes_laboratoires,
                      codes_assortiment, prix_achat_ht[positions], dates, nombre_jours)
        totaux["lignes_commande"] += len(resultat.commandes)

        # Stock : stock initial, inventaires de fin de mois, démarque, dotations.
        ecrivain.ecrire("stock", "stock_initial", pd.DataFrame({
            "code_pharmacie": code_pharmacie, "code_produit": codes_assortiment,
            "date_stock": parametres.date_debut, "quantite_en_stock": resultat.stock_initial}))
        for jour, stock in resultat.inventaires:
            ecrivain.ecrire_par_mois("stock", "inventaires", pd.DataFrame({
                "code_pharmacie": code_pharmacie, "code_produit": codes_assortiment,
                "date_inventaire": dates.iat[jour], "quantite_en_stock": stock}), "date_inventaire")
        demarque = resultat.demarque
        ecrivain.ecrire("stock", "demarque", pd.DataFrame({
            "code_pharmacie": code_pharmacie, "date_demarque": dates.iloc[demarque.jour.to_numpy(dtype=np.int64)].to_numpy(),
            "code_produit": codes_assortiment[demarque.rang_produit.to_numpy(dtype=np.int64)],
            "quantite": demarque.quantite.to_numpy(), "motif": demarque.motif.to_numpy()}))
        dotations = resultat.dotations
        ecrivain.ecrire("stock", "dotations_gratuites", pd.DataFrame({
            "code_pharmacie": code_pharmacie, "date_reception": dates.iloc[dotations.jour.to_numpy(dtype=np.int64)].to_numpy(),
            "code_produit": codes_assortiment[dotations.rang_produit.to_numpy(dtype=np.int64)],
            "quantite": dotations.quantite.to_numpy(), "code_campagne": dotations.code_campagne.to_numpy()}))

        # Mises en avant : ce que voit la pharmacie, puis la vérité terrain à part.
        diffusions = pd.DataFrame([{
            "code_diffusion": f"DIF-{code_pharmacie}-{numero + 1:05d}", "code_pharmacie": code_pharmacie,
            "code_emplacement": diffusion.code_emplacement, "type_emplacement": diffusion.type_emplacement,
            "code_produit": codes_produits[diffusion.position_produit], "date_debut": dates.iat[diffusion.jour_debut],
            "date_fin": dates.iat[diffusion.jour_fin], "nombre_semaines": diffusion.nombre_semaines,
            "code_campagne": diffusion.code_campagne} for numero, diffusion in enumerate(planning.diffusions)])
        ecrivain.ecrire("marketing", "diffusions", diffusions)
        if len(diffusions):
            verite = resultat.verite_diffusions
            verite.insert(0, "code_diffusion", diffusions.code_diffusion.to_numpy())
            verite.insert(1, "effet_reel", [diffusion.effet_reel for diffusion in planning.diffusions])
            ecrivain.ecrire("_verite_terrain", "effet_reel_diffusions", verite)
        totaux["diffusions"] += len(diffusions)
        for jour, quantite_perdue in resultat.demande_perdue_par_mois:
            avec_perte = quantite_perdue > 0
            ecrivain.ecrire("_verite_terrain", "demande_perdue_par_mois", pd.DataFrame({
                "code_pharmacie": code_pharmacie, "mois": f"{dates.iat[jour]:%Y-%m}",
                "code_produit": codes_assortiment[avec_perte], "quantite_perdue": quantite_perdue[avec_perte]}))
        afficher(f"  {code_pharmacie} : {len(tickets)} tickets, {len(resultat.commandes)} lignes de commande")

    resume = {
        "parametres": {nom: str(valeur) for nom, valeur in vars(parametres).items()},
        "totaux": totaux,
        "fichiers": ecrivain.fichiers_ecrits,
        "duree_secondes": round(time.time() - heure_depart, 1),
    }
    (Path(dossier_sortie) / "manifeste.json").write_text(json.dumps(resume, ensure_ascii=False, indent=2), encoding="utf-8")
    return resume


def ecrire_achats(ecrivain: EcrivainCsv, commandes: pd.DataFrame, code_pharmacie: str, code_grossiste: str,
                  codes_laboratoires: list[str], codes_assortiment: np.ndarray, prix_achat_ht: np.ndarray,
                  dates: pd.Series, nombre_jours: int) -> None:
    """Transforme les commandes simulées en trois fichiers : en-têtes, lignes de commande, lignes de réception."""
    if commandes.empty:
        return
    commandes = commandes.copy()
    rang_fournisseur = commandes.rang_fournisseur.to_numpy(dtype=np.int64)
    est_grossiste = rang_fournisseur < 0
    commandes["code_fournisseur"] = np.where(est_grossiste, code_grossiste,
                                             np.array(codes_laboratoires)[np.maximum(rang_fournisseur, 0)])
    commandes["date_commande"] = dates.iloc[commandes.jour.to_numpy(dtype=np.int64)].to_numpy()
    commandes["date_livraison_prevue"] = dates.iloc[commandes.jour_livraison.to_numpy(dtype=np.int64)].to_numpy()
    # Une commande = une pharmacie + un fournisseur + un jour.
    commandes["code_commande"] = ("CMD-" + code_pharmacie + "-" + pd.to_datetime(commandes.date_commande)
                                  .dt.strftime("%Y%m%d") + "-" + commandes.code_fournisseur)
    commandes["code_produit"] = codes_assortiment[commandes.rang_produit.to_numpy(dtype=np.int64)]
    prix = prix_achat_ht[commandes.rang_produit.to_numpy(dtype=np.int64)]
    commandes["prix_achat_ht"] = np.round(np.where(est_grossiste, prix * SURCOUT_GROSSISTE, prix), 2)
    commandes = commandes.sort_values(["code_commande", "code_produit"]).reset_index(drop=True)
    commandes["numero_ligne"] = commandes.groupby("code_commande").cumcount() + 1

    entetes = commandes.groupby("code_commande", as_index=False).agg(
        code_fournisseur=("code_fournisseur", "first"), date_commande=("date_commande", "first"),
        date_livraison_prevue=("date_livraison_prevue", "first"), nombre_lignes=("numero_ligne", "size"))
    entetes.insert(1, "code_pharmacie", code_pharmacie)
    ecrivain.ecrire_par_mois("achats", "commandes", entetes, "date_commande")
    ecrivain.ecrire_par_mois("achats", "lignes_commande", commandes[[
        "code_commande", "numero_ligne", "code_produit", "quantite_commandee", "unites_gratuites_prevues",
        "prix_achat_ht", "date_commande"]], "date_commande")

    # Réceptions : seulement pour les livraisons arrivées avant la fin de la période.
    livrees = commandes[commandes.jour_livraison < nombre_jours].copy()
    livrees["motif_ecart"] = livrees.statut.map({STATUT_RUPTURE: "RUPTURE_FOURNISSEUR",
                                                 STATUT_PARTIELLE: "LIVRAISON_PARTIELLE"}).fillna("")
    receptions = livrees.rename(columns={"date_livraison_prevue": "date_reception", "quantite_livree": "quantite_recue",
                                         "unites_gratuites_livrees": "unites_gratuites_recues"})
    ecrivain.ecrire_par_mois("achats", "lignes_reception", receptions[[
        "code_commande", "numero_ligne", "code_produit", "date_reception", "quantite_recue", "unites_gratuites_recues",
        "motif_ecart"]].assign(code_pharmacie=code_pharmacie), "date_reception")
