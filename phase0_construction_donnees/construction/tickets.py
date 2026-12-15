"""Découpe des ventes journalières en tickets de caisse.

Entrée : pour une pharmacie, les ventes par jour et par produit.
Sortie : les en-têtes de tickets et les lignes de tickets.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MODES_PAIEMENT = np.array(["CB", "ESPECES", "SANS_CONTACT_MOBILE", "CHEQUE"])
PROBABILITES_PAIEMENT = [0.78, 0.15, 0.05, 0.02]
PART_TICKETS_CARTE_FIDELITE = 0.08
REMISE_CARTE_FIDELITE = 0.05


def eclater_en_lignes(ventes: pd.DataFrame) -> pd.DataFrame:
    """Transforme « 3 unités en 2 lignes » en deux lignes : une de 2 unités, une de 1 unité."""
    lignes = ventes.loc[ventes.index.repeat(ventes.nombre_lignes)].reset_index(drop=True)
    numero_dans_vente = lignes.groupby(["jour", "rang_produit"]).cumcount()
    unites_en_plus = (lignes.quantite - lignes.nombre_lignes).where(numero_dans_vente == 0, 0)
    lignes["quantite"] = 1 + unites_en_plus
    return lignes[["jour", "rang_produit", "quantite"]]


def tirer_minutes(nombre_tickets: int, aleatoire: np.random.Generator) -> np.ndarray:
    """Heure de passage en caisse, en minutes depuis minuit.

    Deux pics : fin de matinée et fin d'après-midi. Ouverture de 9 h à 19 h 30.
    """
    tirage = aleatoire.random(nombre_tickets)
    minutes = np.where(tirage < 0.45, aleatoire.normal(11.3 * 60, 60, nombre_tickets),
                       np.where(tirage < 0.90, aleatoire.normal(17.5 * 60, 65, nombre_tickets),
                                aleatoire.uniform(9 * 60, 19.5 * 60, nombre_tickets)))
    return np.clip(minutes, 9 * 60, 19 * 60 + 29).astype(np.int64)


def construire_tickets(ventes: pd.DataFrame, code_pharmacie: str, codes_produits: np.ndarray, prix_par_annee: dict,
                       dates: pd.Series, est_reguliere: bool,
                       aleatoire: np.random.Generator) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Regroupe les lignes de vente d'une pharmacie en tickets.

    prix_par_annee : {année: tableau des prix TTC, dans l'ordre de l'assortiment}.
    """
    colonnes_tickets = ["code_ticket", "code_pharmacie", "date_vente", "heure_vente", "nombre_lignes", "nombre_articles",
                        "montant_avant_remise_ttc", "remise_ttc", "montant_ttc", "mode_paiement"]
    colonnes_lignes = ["code_ticket", "numero_ligne", "code_produit", "quantite", "prix_unitaire_ttc", "remise_ttc",
                       "montant_ttc", "date_vente"]
    if ventes.empty:
        return pd.DataFrame(columns=colonnes_tickets), pd.DataFrame(columns=colonnes_lignes)

    lignes = eclater_en_lignes(ventes)
    # Mélange des lignes d'une même journée, puis répartition dans les tickets.
    lignes["tri_hasard"] = aleatoire.random(len(lignes)) if not est_reguliere else np.arange(len(lignes))
    lignes = lignes.sort_values(["jour", "tri_hasard"]).reset_index(drop=True)
    rang_dans_jour = lignes.groupby("jour").cumcount().to_numpy()
    if est_reguliere:
        # Pharmacie test : toujours 2 lignes par ticket.
        numero_ticket_du_jour = rang_dans_jour // 2
    else:
        # Un panier moyen compte entre 1,6 et 2 lignes.
        lignes_par_jour = lignes.groupby("jour").jour.transform("size").to_numpy()
        tickets_par_jour = np.maximum(1, np.round(lignes_par_jour / aleatoire.uniform(1.6, 2.0, len(lignes)))).astype(np.int64)
        numero_ticket_du_jour = (aleatoire.random(len(lignes)) * tickets_par_jour).astype(np.int64)
    lignes["numero_ticket_du_jour"] = numero_ticket_du_jour
    # Un même produit deux fois dans un ticket : on fusionne les lignes.
    lignes = lignes.groupby(["jour", "numero_ticket_du_jour", "rang_produit"], as_index=False).quantite.sum()

    tickets = lignes[["jour", "numero_ticket_du_jour"]].drop_duplicates().reset_index(drop=True)
    nombre_tickets = len(tickets)
    if est_reguliere:
        tickets["minutes"] = 9 * 60 + (tickets.numero_ticket_du_jour * 5) % (10 * 60)
        tickets["carte_fidelite"] = False
        tickets["mode_paiement"] = "CB"
    else:
        tickets["minutes"] = tirer_minutes(nombre_tickets, aleatoire)
        tickets["carte_fidelite"] = aleatoire.random(nombre_tickets) < PART_TICKETS_CARTE_FIDELITE
        tickets["mode_paiement"] = MODES_PAIEMENT[aleatoire.choice(len(MODES_PAIEMENT), size=nombre_tickets,
                                                                   p=PROBABILITES_PAIEMENT)]
    # Les tickets sont numérotés dans l'ordre de la journée : 0001, 0002...
    tickets = tickets.sort_values(["jour", "minutes", "numero_ticket_du_jour"]).reset_index(drop=True)
    tickets["numero_chrono"] = tickets.groupby("jour").cumcount() + 1
    tickets["date_vente"] = dates.iloc[tickets.jour.to_numpy()].to_numpy()
    tickets["code_ticket"] = (code_pharmacie + "-" + pd.to_datetime(tickets.date_vente).dt.strftime("%Y%m%d") + "-"
                              + tickets.numero_chrono.astype(str).str.zfill(4))
    tickets["heure_vente"] = [f"{minutes // 60:02d}:{minutes % 60:02d}" for minutes in tickets.minutes]

    # Prix et remises ligne par ligne.
    lignes = lignes.merge(tickets[["jour", "numero_ticket_du_jour", "code_ticket", "carte_fidelite", "date_vente"]],
                          on=["jour", "numero_ticket_du_jour"])
    annees = pd.to_datetime(lignes.date_vente).dt.year.to_numpy()
    prix_unitaire = np.empty(len(lignes))
    for annee, prix in prix_par_annee.items():
        dans_annee = annees == annee
        prix_unitaire[dans_annee] = prix[lignes.rang_produit.to_numpy()[dans_annee]]
    lignes["prix_unitaire_ttc"] = prix_unitaire
    montant_brut = np.round(lignes.quantite * lignes.prix_unitaire_ttc, 2)
    lignes["remise_ttc"] = np.where(lignes.carte_fidelite, np.round(montant_brut * REMISE_CARTE_FIDELITE, 2), 0.0)
    lignes["montant_ttc"] = np.round(montant_brut - lignes.remise_ttc, 2)
    lignes["code_produit"] = codes_produits[lignes.rang_produit.to_numpy()]
    lignes = lignes.sort_values(["code_ticket", "code_produit"]).reset_index(drop=True)
    lignes["numero_ligne"] = lignes.groupby("code_ticket").cumcount() + 1

    # En-têtes : totaux du ticket = somme de ses lignes.
    totaux = lignes.groupby("code_ticket").agg(nombre_lignes=("numero_ligne", "size"), nombre_articles=("quantite", "sum"),
                                               remise_ttc=("remise_ttc", "sum"), montant_ttc=("montant_ttc", "sum"))
    tickets = tickets.merge(totaux, on="code_ticket")
    tickets["remise_ttc"] = tickets.remise_ttc.round(2)
    tickets["montant_ttc"] = tickets.montant_ttc.round(2)
    tickets["montant_avant_remise_ttc"] = (tickets.montant_ttc + tickets.remise_ttc).round(2)
    tickets["code_pharmacie"] = code_pharmacie
    tickets = tickets.sort_values(["date_vente", "heure_vente", "code_ticket"])
    return tickets[colonnes_tickets], lignes[colonnes_lignes]
