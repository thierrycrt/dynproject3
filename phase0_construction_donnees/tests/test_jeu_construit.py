"""Tests du jeu construit : cohérence, reproductibilité, réalisme."""
from __future__ import annotations

import json
import shutil

import numpy as np
import pandas as pd

import controler_coherence
from construction.orchestration import construire_jeu_de_donnees
from conftest import PARAMETRES_ESSAI


def lire(dossier, sous_dossier, motif):
    return controler_coherence.lire(dossier, sous_dossier, motif)


def test_fichiers_attendus_presents(jeu_essai):
    for chemin in ["referentiels/produits.csv", "referentiels/pharmacies.csv", "referentiels/assortiment.csv",
                   "referentiels/tarifs_vente.csv", "referentiels/conditions_unites_gratuites.csv",
                   "achats/ruptures_fournisseurs.csv", "marketing/campagnes.csv", "marketing/diffusions.csv",
                   "stock/stock_initial.csv", "stock/demarque.csv", "stock/dotations_gratuites.csv",
                   "ventes/tickets_2025-06.csv", "ventes/lignes_tickets_2025-06.csv", "achats/commandes_2025-06.csv",
                   "achats/lignes_reception_2025-06.csv", "stock/inventaires_2025-06.csv",
                   "_verite_terrain/effet_reel_diffusions.csv", "manifeste.json"]:
        assert (jeu_essai / chemin).is_file(), chemin


def test_jeu_coherent(jeu_essai):
    assert controler_coherence.controler(jeu_essai) == []


def test_le_controle_detecte_une_erreur(jeu_essai, tmp_path):
    """On abîme une copie du jeu : le contrôle doit le voir."""
    copie = tmp_path / "copie"
    shutil.copytree(jeu_essai, copie)
    fichier = copie / "stock" / "inventaires_2025-06.csv"
    inventaire = pd.read_csv(fichier, sep=";", decimal=",")
    inventaire.loc[0, "quantite_en_stock"] += 5
    inventaire.to_csv(fichier, sep=";", decimal=",", index=False)
    erreurs = controler_coherence.controler(copie)
    assert any(erreur.startswith("C01") for erreur in erreurs)


def test_meme_graine_memes_fichiers(jeu_essai, tmp_path):
    construire_jeu_de_donnees(PARAMETRES_ESSAI, tmp_path, afficher=lambda message: None)
    for fichier in ["referentiels/produits.csv", "ventes/lignes_tickets_2025-03.csv", "achats/lignes_commande_2025-03.csv"]:
        assert (jeu_essai / fichier).read_bytes() == (tmp_path / fichier).read_bytes(), fichier


def test_pharmacie_test_reguliere(jeu_essai):
    tickets = lire(jeu_essai, "ventes", "tickets_*.csv")
    tickets_test = tickets[tickets.code_pharmacie == "PH0000"]
    assert (tickets_test.mode_paiement == "CB").all()
    assert (tickets_test.remise_ttc == 0).all()
    assert (lire(jeu_essai, "stock", "demarque.csv").code_pharmacie != "PH0000").all()
    verite = lire(jeu_essai, "_verite_terrain", "effet_reel_diffusions.csv")
    verite_test = verite[verite.code_diffusion.str.contains("PH0000")]
    assert set(verite_test.effet_reel) <= {2.0, 1.5}


def test_unites_gratuites_presentes(jeu_essai):
    receptions = lire(jeu_essai, "achats", "lignes_reception_*.csv")
    assert receptions.unites_gratuites_recues.sum() > 0
    assert (receptions.motif_ecart == "RUPTURE_FOURNISSEUR").any()


def test_tete_de_gondole_augmente_les_ventes(jeu_essai):
    """Pendant une diffusion, le produit se vend plus que sa demande normale."""
    verite = lire(jeu_essai, "_verite_terrain", "effet_reel_diffusions.csv")
    hors_test = verite[~verite.code_diffusion.str.contains("PH0000")]
    rapport = hors_test.quantite_vendue_pendant.sum() / hors_test.demande_sans_diffusion.sum()
    assert 1.2 < rapport < 3.0


def test_saisonnalite_solaire(jeu_essai):
    lignes = lire(jeu_essai, "ventes", "lignes_tickets_*.csv")
    produits = lire(jeu_essai, "referentiels", "produits.csv")
    solaire = lignes.merge(produits[["code_produit", "categorie"]], on="code_produit")
    solaire = solaire[solaire.categorie == "Solaire"]
    mois = pd.to_datetime(solaire.date_vente).dt.month
    ventes_ete = solaire[mois.isin([6, 7, 8])].quantite.sum()
    ventes_hiver = solaire[mois.isin([12, 1, 2])].quantite.sum()
    assert ventes_ete > 3 * ventes_hiver


def test_ventes_aucune_donnee_tg_visible(jeu_essai):
    """Les fichiers de ventes ne disent pas si un produit était en tête de gondole."""
    lignes = lire(jeu_essai, "ventes", "lignes_tickets_*.csv")
    assert not any("diffusion" in colonne or "gondole" in colonne for colonne in lignes.columns)


def test_manquants_notes_au_comptoir(jeu_essai):
    """Les unités non servies (stock vide) sont dans ventes/manquants, sans info de mise en avant."""
    manquants = lire(jeu_essai, "ventes", "manquants_*.csv")
    assert len(manquants) > 0
    assert list(manquants.columns) == ["code_pharmacie", "date_manquant", "code_produit", "quantite_non_servie"]
    assert (manquants.quantite_non_servie > 0).all()


def test_le_controle_detecte_un_manquant_faux(jeu_essai, tmp_path):
    copie = tmp_path / "copie"
    shutil.copytree(jeu_essai, copie)
    fichier = sorted((copie / "ventes").glob("manquants_*.csv"))[0]
    manquants = pd.read_csv(fichier, sep=";", decimal=",")
    manquants.loc[0, "quantite_non_servie"] += 3
    manquants.to_csv(fichier, sep=";", decimal=",", index=False)
    assert any(erreur.startswith("C07") for erreur in controler_coherence.controler(copie))


def test_manifeste(jeu_essai):
    manifeste = json.loads((jeu_essai / "manifeste.json").read_text(encoding="utf-8"))
    assert manifeste["totaux"]["tickets"] > 1000
    assert np.isfinite(manifeste["duree_secondes"])
