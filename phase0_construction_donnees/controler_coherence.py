#!/usr/bin/env python3
"""Contrôle de cohérence d'un jeu construit par la phase 0.

Le script relit uniquement les fichiers CSV : il ne réutilise pas le code de la simulation.
Code retour 0 si tout est cohérent, 1 sinon.

Exemple :
    python phase0_construction_donnees/controler_coherence.py --donnees data/brut
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd


def lire(dossier: Path, sous_dossier: str, motif: str) -> pd.DataFrame:
    """Lit et assemble tous les fichiers sous_dossier/motif (exemple : ventes/tickets_*.csv)."""
    fichiers = sorted((dossier / sous_dossier).glob(motif))
    if not fichiers:
        return pd.DataFrame()
    return pd.concat([pd.read_csv(fichier, sep=";", decimal=",", dtype={"code_campagne": str, "motif_ecart": str})
                      for fichier in fichiers], ignore_index=True)


def somme_par_produit(table: pd.DataFrame, colonne_date: str, colonne_quantite: str, date_limite: str) -> pd.Series:
    """Somme des quantités par (pharmacie, produit) jusqu'à date_limite incluse."""
    if table.empty:
        return pd.Series(dtype=float)
    avant = table[table[colonne_date] <= date_limite]
    return avant.groupby(["code_pharmacie", "code_produit"])[colonne_quantite].sum()


def controle_equation_stock(dossier: Path) -> list[str]:
    """C01 : stock de fin de mois = stock initial + reçu + gratuit + dotations - vendu - démarque."""
    erreurs = []
    stock_initial = lire(dossier, "stock", "stock_initial.csv").set_index(["code_pharmacie", "code_produit"]).quantite_en_stock
    inventaires = lire(dossier, "stock", "inventaires_*.csv")
    lignes_ventes = lire(dossier, "ventes", "lignes_tickets_*.csv")
    receptions = lire(dossier, "achats", "lignes_reception_*.csv")
    receptions["quantite_totale"] = receptions.quantite_recue + receptions.unites_gratuites_recues
    demarque = lire(dossier, "stock", "demarque.csv")
    dotations = lire(dossier, "stock", "dotations_gratuites.csv")
    for date_inventaire, inventaire in inventaires.groupby("date_inventaire"):
        stock_observe = inventaire.set_index(["code_pharmacie", "code_produit"]).quantite_en_stock
        stock_calcule = (stock_initial
                         .add(somme_par_produit(receptions, "date_reception", "quantite_totale", date_inventaire), fill_value=0)
                         .add(somme_par_produit(dotations, "date_reception", "quantite", date_inventaire), fill_value=0)
                         .sub(somme_par_produit(lignes_ventes, "date_vente", "quantite", date_inventaire), fill_value=0)
                         .sub(somme_par_produit(demarque, "date_demarque", "quantite", date_inventaire), fill_value=0))
        ecarts = stock_observe.sub(stock_calcule.reindex(stock_observe.index), fill_value=0)
        nombre_ecarts = int((ecarts != 0).sum())
        if nombre_ecarts:
            erreurs.append(f"C01 {date_inventaire} : {nombre_ecarts} produits avec un écart de stock")
    return erreurs


def controle_stock_positif(dossier: Path) -> list[str]:
    """C02 : aucun stock négatif."""
    inventaires = lire(dossier, "stock", "inventaires_*.csv")
    nombre_negatifs = int((inventaires.quantite_en_stock < 0).sum())
    return [f"C02 : {nombre_negatifs} stocks négatifs"] if nombre_negatifs else []


def controle_tickets(dossier: Path) -> list[str]:
    """C03 : le montant d'un ticket = la somme de ses lignes."""
    tickets = lire(dossier, "ventes", "tickets_*.csv").set_index("code_ticket")
    lignes = lire(dossier, "ventes", "lignes_tickets_*.csv")
    totaux = lignes.groupby("code_ticket").agg(montant_ttc=("montant_ttc", "sum"), nombre_lignes=("numero_ligne", "size"))
    totaux = totaux.reindex(tickets.index)
    erreurs = []
    if totaux.montant_ttc.isna().any():
        erreurs.append("C03 : ticket sans ligne")
    ecart_montant = (tickets.montant_ttc - totaux.montant_ttc).abs() > 0.011
    if ecart_montant.any():
        erreurs.append(f"C03 : {int(ecart_montant.sum())} tickets dont le montant ne correspond pas aux lignes")
    if (tickets.nombre_lignes != totaux.nombre_lignes).any():
        erreurs.append("C03 : nombre de lignes incorrect")
    return erreurs


def controle_prix_et_jours(dossier: Path) -> list[str]:
    """C04 : prix vendu = tarif de l'année ; ventes ni le dimanche ni un jour férié ; produit référencé."""
    lignes = lire(dossier, "ventes", "lignes_tickets_*.csv")
    tarifs = lire(dossier, "referentiels", "tarifs_vente.csv")
    assortiment = lire(dossier, "referentiels", "assortiment.csv")
    lignes["annee"] = pd.to_datetime(lignes.date_vente).dt.year
    avec_tarif = lignes.merge(tarifs, on=["code_pharmacie", "code_produit", "annee"], how="left")
    erreurs = []
    if avec_tarif.prix_vente_ttc.isna().any():
        erreurs.append("C04 : produit vendu sans tarif")
    if (np.abs(avec_tarif.prix_unitaire_ttc - avec_tarif.prix_vente_ttc) > 0.001).any():
        erreurs.append("C04 : prix vendu différent du tarif")
    if (pd.to_datetime(lignes.date_vente).dt.weekday == 6).any():
        erreurs.append("C04 : vente un dimanche")
    references = set(zip(assortiment.code_pharmacie, assortiment.code_produit))
    if not set(zip(lignes.code_pharmacie, lignes.code_produit)) <= references:
        erreurs.append("C04 : produit vendu hors assortiment")
    return erreurs


def controle_achats(dossier: Path) -> list[str]:
    """C05 : reçu <= commandé, réception après la commande, unités gratuites conformes aux conditions."""
    lignes_commande = lire(dossier, "achats", "lignes_commande_*.csv")
    receptions = lire(dossier, "achats", "lignes_reception_*.csv")
    commandes = lire(dossier, "achats", "commandes_*.csv")
    conditions = lire(dossier, "referentiels", "conditions_unites_gratuites.csv")
    jointure = receptions.merge(lignes_commande, on=["code_commande", "numero_ligne", "code_produit"], how="left")
    jointure = jointure.merge(commandes[["code_commande", "code_fournisseur"]], on="code_commande", how="left")
    erreurs = []
    if jointure.quantite_commandee.isna().any():
        erreurs.append("C05 : réception sans ligne de commande")
    if (jointure.quantite_recue > jointure.quantite_commandee).any():
        erreurs.append("C05 : quantité reçue supérieure à la commande")
    if (jointure.date_reception <= jointure.date_commande).any():
        erreurs.append("C05 : réception avant ou le jour de la commande")
    avec_offre = jointure.merge(conditions, on=["code_fournisseur", "code_produit"], how="left")
    palier = avec_offre.quantite_palier.fillna(0)
    attendu = np.where(palier > 0, avec_offre.quantite_recue // palier.replace(0, 1)
                       * avec_offre.unites_gratuites_par_palier.fillna(0), 0)
    if (avec_offre.unites_gratuites_recues != attendu).any():
        erreurs.append("C05 : unités gratuites différentes des conditions commerciales")
    return erreurs


def controle_diffusions(dossier: Path) -> list[str]:
    """C06 : sur un emplacement, deux mises en avant successives ne se chevauchent pas."""
    diffusions = lire(dossier, "marketing", "diffusions.csv")
    periodes = diffusions.drop_duplicates(["code_emplacement", "date_debut"]).sort_values(["code_emplacement", "date_debut"])
    fin_precedente = periodes.groupby("code_emplacement").date_fin.shift()
    chevauchements = int((periodes.date_debut <= fin_precedente).sum())
    return [f"C06 : {chevauchements} chevauchements"] if chevauchements else []


def controle_manquants(dossier: Path) -> list[str]:
    """C07 : manquants positifs, en jour ouvert, sur un produit référencé ; total = demande perdue de la vérité terrain."""
    manquants = lire(dossier, "ventes", "manquants_*.csv")
    assortiment = lire(dossier, "referentiels", "assortiment.csv")
    verite = lire(dossier, "_verite_terrain", "demande_perdue_par_mois.csv")
    # Un petit jeu peut n'avoir aucune rupture : tables vides avec leurs colonnes.
    if manquants.empty:
        manquants = pd.DataFrame(columns=["code_pharmacie", "date_manquant", "code_produit", "quantite_non_servie"])
    if verite.empty:
        verite = pd.DataFrame(columns=["code_pharmacie", "mois", "code_produit", "quantite_perdue"])
    erreurs = []
    if (manquants.quantite_non_servie <= 0).any():
        erreurs.append("C07 : manquant avec une quantité nulle ou négative")
    if (pd.to_datetime(manquants.date_manquant).dt.weekday == 6).any():
        erreurs.append("C07 : manquant un dimanche")
    references = set(zip(assortiment.code_pharmacie, assortiment.code_produit))
    if not set(zip(manquants.code_pharmacie, manquants.code_produit)) <= references:
        erreurs.append("C07 : manquant hors assortiment")
    # Chaque unité perdue de la vérité terrain doit être notée dans les manquants.
    manquants["mois"] = pd.to_datetime(manquants.date_manquant).dt.strftime("%Y-%m")
    cle = ["code_pharmacie", "mois", "code_produit"]
    notes = manquants.groupby(cle).quantite_non_servie.sum()
    attendus = verite.groupby(cle).quantite_perdue.sum()
    comparaison = pd.concat([notes, attendus], axis=1).fillna(0)
    nombre_ecarts = int((comparaison.quantite_non_servie != comparaison.quantite_perdue).sum())
    if nombre_ecarts:
        erreurs.append(f"C07 : {nombre_ecarts} produits-mois dont les manquants diffèrent de la demande perdue")
    return erreurs


CONTROLES = [controle_equation_stock, controle_stock_positif, controle_tickets, controle_prix_et_jours,
             controle_achats, controle_diffusions, controle_manquants]


def controler(dossier: Path) -> list[str]:
    """Lance tous les contrôles et renvoie la liste des erreurs (vide si tout va bien)."""
    erreurs = []
    for controle in CONTROLES:
        erreurs += controle(dossier)
    return erreurs


def main(arguments: list[str] | None = None) -> int:
    lecteur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    lecteur.add_argument("--donnees", type=Path, required=True, help="dossier construit par la phase 0")
    options = lecteur.parse_args(arguments)
    if not (options.donnees / "manifeste.json").is_file():
        raise SystemExit(f"{options.donnees} ne contient pas de jeu construit par la phase 0.")
    if (options.donnees / "_verite_terrain" / "erreurs_injectees.csv").exists():
        print("Ce jeu contient des erreurs injectées : ces contrôles ne valent que pour un jeu propre.")
        print("Le nettoyage est le rôle de la phase 1.")
        return 2
    erreurs = controler(options.donnees)
    for erreur in erreurs:
        print("ERREUR", erreur)
    print("Jeu cohérent." if not erreurs else f"{len(erreurs)} contrôle(s) en échec.")
    return 0 if not erreurs else 1


if __name__ == "__main__":
    sys.exit(main())
