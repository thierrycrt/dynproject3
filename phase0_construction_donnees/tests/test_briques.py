"""Tests des briques : paramètres, calendrier, référentiels, écriture."""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd
import pytest

from construction.calendrier import construire_calendrier, date_de_paques, facteur_saisonnier, jours_feries
from construction.ecriture import EcrivainCsv
from construction.parametres import Parametres
from construction import referentiels


# --- Paramètres -------------------------------------------------------------
def test_parametres_par_defaut_valides():
    parametres = Parametres()
    assert parametres.nombre_jours == 730


@pytest.mark.parametrize("valeurs_fausses", [
    {"nombre_pharmacies": -1},
    {"nombre_produits_catalogue": 10},
    {"nombre_produits_par_pharmacie": 5000},
    {"date_debut": dt.date(2026, 1, 1), "date_fin": dt.date(2025, 1, 1)},
    {"date_debut": dt.date(2010, 1, 1), "date_fin": dt.date(2025, 1, 1)},
    {"nombre_pharmacies": 0, "avec_pharmacie_test": False},
])
def test_parametres_hors_bornes_refuses(valeurs_fausses):
    with pytest.raises(ValueError):
        Parametres(**valeurs_fausses)


# --- Calendrier -------------------------------------------------------------
@pytest.mark.parametrize("annee, paques_attendu", [
    (2024, dt.date(2024, 3, 31)), (2025, dt.date(2025, 4, 20)), (2026, dt.date(2026, 4, 5)),
])
def test_date_de_paques(annee, paques_attendu):
    assert date_de_paques(annee) == paques_attendu


def test_onze_jours_feries():
    feries_2025 = jours_feries(2025)
    assert len(feries_2025) == 11
    assert dt.date(2025, 6, 9) in feries_2025          # lundi de Pentecôte 2025


def test_fermeture_dimanche_et_feries():
    calendrier = construire_calendrier(dt.date(2025, 1, 1), 365)
    assert not calendrier.est_ouvert.iat[0]                     # 1er janvier
    dimanches = calendrier[calendrier.jour_semaine == 6]
    assert not dimanches.est_ouvert.any()
    # Le prochain jour ouvert d'un jour ouvert est lui-même.
    ouverts = calendrier[calendrier.est_ouvert]
    assert (ouverts.prochain_jour_ouvert == ouverts.index).all()


def test_solaire_plus_fort_en_ete():
    juillet, janvier = facteur_saisonnier("Solaire", np.array([196, 15]))
    assert juillet > 3 * janvier


# --- Référentiels -----------------------------------------------------------
def test_produits_coherents():
    aleatoire = np.random.default_rng(1)
    produits = referentiels.construire_produits(Parametres(nombre_produits_catalogue=500, nombre_produits_par_pharmacie=100), aleatoire)
    assert len(produits) == 500
    assert produits.code_produit.is_unique and produits.code_ean13.is_unique
    assert produits.libelle.is_unique
    assert (produits.prix_public_conseille_ttc > produits.prix_achat_ht).all()
    assert produits.code_laboratoire.notna().all()


def test_gros_vendeurs_entre_3_et_7_par_semaine():
    aleatoire = np.random.default_rng(1)
    produits = referentiels.construire_produits(Parametres(nombre_produits_catalogue=500, nombre_produits_par_pharmacie=100), aleatoire)
    # Ventes visées en unités par semaine.
    ventes_semaine = produits.ventes_moyennes_jour / referentiels.LIGNES_JOUR_POUR_UNE_UNITE_SEMAINE
    gros_vendeurs = ventes_semaine[ventes_semaine >= 3 - 0.01]
    # 20 % du catalogue, tous entre 3 et 7.
    assert len(gros_vendeurs) == 100
    assert gros_vendeurs.max() <= 7 + 0.01
    # Les autres restent sous 2,5 par semaine.
    assert ventes_semaine[ventes_semaine < 3 - 0.01].max() <= 2.5 + 0.01
    # Les best-sellers sont tous des gros vendeurs.
    est_best_seller = produits.libelle.str.contains(referentiels.MOTS_BEST_SELLERS)
    assert (ventes_semaine[est_best_seller] >= 3 - 0.01).all()


def test_cle_ean13():
    # Exemple connu : 400638133393 donne la clé 1.
    assert referentiels.calculer_ean13(np.array([400638133393])) == ["4006381333931"]


def test_pharmacie_test_presente():
    pharmacies = referentiels.construire_pharmacies(Parametres(nombre_pharmacies=3), np.random.default_rng(1))
    assert pharmacies.code_pharmacie.tolist()[0] == "PH0000"
    assert pharmacies.est_pharmacie_test.sum() == 1
    assert len(pharmacies) == 4


# --- Écriture ---------------------------------------------------------------
@pytest.mark.parametrize("sous_dossier, nom", [
    ("../ailleurs", "fichier"), ("ventes", "../../evasion"), ("ventes", "nom avec espace"), ("inconnu", "fichier"),
])
def test_ecriture_refuse_les_noms_dangereux(tmp_path, sous_dossier, nom):
    ecrivain = EcrivainCsv(tmp_path)
    with pytest.raises(ValueError):
        ecrivain.ecrire(sous_dossier, nom, pd.DataFrame({"colonne": [1]}))


def test_ecriture_ajoute_sans_repeter_l_entete(tmp_path):
    ecrivain = EcrivainCsv(tmp_path)
    ecrivain.ecrire("ventes", "essai", pd.DataFrame({"quantite": [1], "prix": [2.5]}))
    ecrivain.ecrire("ventes", "essai", pd.DataFrame({"quantite": [3], "prix": [4.5]}))
    relu = pd.read_csv(tmp_path / "ventes" / "essai.csv", sep=";", decimal=",")
    assert relu.quantite.tolist() == [1, 3]
    assert relu.prix.tolist() == [2.5, 4.5]
