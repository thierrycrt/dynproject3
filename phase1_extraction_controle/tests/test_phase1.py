"""Tests de la phase 1 sur des jeux construits par la phase 0."""
from __future__ import annotations

import json
import shutil

import pandas as pd

import evaluer_controles
from conftest import DATE_EXTRACTION, sans_message
from controle.orchestration import empreintes_des_fichiers, executer_phase1
from controle.schemas import TABLES


def lire(chemin):
    return pd.read_csv(chemin, sep=";", dtype=str, keep_default_na=False)


# --- Jeu propre : rien ne doit être arrêté ---------------------------------------
def test_jeu_propre_aucune_alerte(controle_propre):
    manifeste = json.loads((controle_propre / "manifeste.json").read_text(encoding="utf-8"))
    assert manifeste["lignes_rejetees"] == 0
    assert manifeste["lignes_isolees"] == 0
    assert manifeste["valeurs_corrigees"] == 0
    assert not (controle_propre / "quarantaine").exists()


def test_jeu_propre_toutes_les_lignes_gardees(jeu_propre, controle_propre):
    for table in TABLES:
        lignes_source = sum(len(lire(fichier)) for fichier in jeu_propre.glob(table.motif_fichiers))
        lignes_propres = len(lire(controle_propre / "propre" / f"{table.nom}.csv"))
        assert lignes_source == lignes_propres, table.nom


def test_donnees_propres_sans_colonnes_de_suivi(controle_propre):
    lignes = lire(controle_propre / "propre" / "lignes_tickets.csv")
    assert list(lignes.columns) == list(next(table for table in TABLES if table.nom == "lignes_tickets").colonnes)


# --- Jeu avec erreurs : chaque erreur est bien traitée, sans fausse alerte -------
def test_toutes_les_erreurs_bien_traitees(jeu_avec_erreurs, controle_erreurs):
    par_type, fausses_alertes = evaluer_controles.evaluer(jeu_avec_erreurs, controle_erreurs)
    mal_traitees = par_type[par_type.bien_traitees != par_type.nombre]
    assert mal_traitees.empty, mal_traitees.to_string()
    assert fausses_alertes.empty, fausses_alertes.to_string()


def test_aucune_ligne_perdue(jeu_avec_erreurs, controle_erreurs):
    """Chaque ligne lue se retrouve dans propre, isoles ou quarantaine."""
    for table in TABLES:
        lues = sum(len(lire(fichier)) for fichier in jeu_avec_erreurs.glob(table.motif_fichiers))
        ecrites = len(lire(controle_erreurs / "propre" / f"{table.nom}.csv"))
        for sous_dossier in ("isoles", "quarantaine"):
            chemin = controle_erreurs / sous_dossier / f"{table.nom}.csv"
            ecrites += len(lire(chemin)) if chemin.exists() else 0
        assert lues == ecrites, table.nom


def test_quarantaine_explique_chaque_ligne(controle_erreurs):
    for fichier in (controle_erreurs / "quarantaine").glob("*.csv"):
        quarantaine = lire(fichier)
        assert (quarantaine.regle != "").all()
        assert (quarantaine.fichier_source != "").all()
        assert quarantaine.numero_ligne_source.astype(int).min() >= 2


def test_rapport_et_resumes(controle_erreurs):
    page = (controle_erreurs / "rapport_qualite.html").read_text(encoding="utf-8")
    assert "Rapport qualité" in page and "DOUBLON_EXACT" in page
    assert "<script" not in page
    resume = lire(controle_erreurs / "resume_par_table.csv")
    assert set(resume.table) == {table.nom for table in TABLES}


# --- La source n'est jamais modifiée, et la vérité terrain n'est jamais lue -----
def test_source_non_modifiee(jeu_avec_erreurs, tmp_path):
    avant = empreintes_des_fichiers(jeu_avec_erreurs)
    executer_phase1(jeu_avec_erreurs, tmp_path / "sortie", DATE_EXTRACTION, afficher=sans_message)
    assert empreintes_des_fichiers(jeu_avec_erreurs) == avant


def test_resultat_identique_sans_verite_terrain(jeu_avec_erreurs, controle_erreurs, tmp_path):
    copie = tmp_path / "source_sans_verite"
    shutil.copytree(jeu_avec_erreurs, copie, ignore=shutil.ignore_patterns("_verite_terrain"))
    sortie = tmp_path / "sortie"
    executer_phase1(copie, sortie, DATE_EXTRACTION, afficher=sans_message)
    assert (sortie / "corrections.csv").read_bytes() == (controle_erreurs / "corrections.csv").read_bytes()
    for fichier in (controle_erreurs / "propre").glob("*.csv"):
        assert fichier.read_bytes() == (sortie / "propre" / fichier.name).read_bytes(), fichier.name


def test_texte_dangereux_echappe_dans_le_rapport(jeu_propre, tmp_path):
    """Un libellé contenant du HTML ne doit pas s'exécuter dans le rapport."""
    copie = tmp_path / "source"
    shutil.copytree(jeu_propre, copie)
    produits = copie / "referentiels" / "produits.csv"
    lignes = produits.read_text(encoding="utf-8").splitlines()
    valeurs = lignes[1].split(";")
    valeurs[0] = "PARA7777"
    valeurs[1] = ""                                           # EAN vide : la ligne sera rejetée
    valeurs[5] = "<script>alert(1)</script>"
    lignes.append(";".join(valeurs))
    produits.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    executer_phase1(copie, tmp_path / "sortie", DATE_EXTRACTION, afficher=sans_message)
    page = (tmp_path / "sortie" / "rapport_qualite.html").read_text(encoding="utf-8")
    assert "<script>" not in page
    assert "&lt;script&gt;" in page
