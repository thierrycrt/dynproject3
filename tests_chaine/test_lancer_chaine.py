"""Tests de lancer_chaine.py (racine du projet) sur un petit jeu d'essai déjà fait.

Lancement : python -m pytest tests_chaine
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

DOSSIER_PROJET = Path(__file__).resolve().parents[1]
for dossier in (DOSSIER_PROJET, DOSSIER_PROJET / "donnees_essai"):
    if str(dossier) not in sys.path:
        sys.path.insert(0, str(dossier))

import lancer_chaine  # noqa: E402
from donnees_essai import installer_jeu  # noqa: E402

DATE_EXTRACTION = "2026-01-15"


def lancer(dossier_donnees: Path, *autres_options: str) -> int:
    return lancer_chaine.main(["--donnees", str(dossier_donnees), "--date-extraction", DATE_EXTRACTION,
                               *autres_options])


def date_de_modification(chemin: Path) -> int:
    return chemin.stat().st_mtime_ns


@pytest.fixture(scope="module")
def dossier_donnees(tmp_path_factory) -> Path:
    """Un dossier data/ avec seulement data/brut (petit jeu : 2 pharmacies + test, 6 mois)."""
    dossier = tmp_path_factory.mktemp("data")
    installer_jeu("api_petite_chaine", dossier / "brut")
    return dossier


@pytest.fixture(scope="module")
def chaine_complete(dossier_donnees) -> Path:
    """La chaîne complète, lancée une fois pour les tests qui suivent."""
    assert lancer(dossier_donnees) == 0
    return dossier_donnees


# --- Chaîne complète ------------------------------------------------------------------
def test_chaine_complete_produit_les_trois_resultats(chaine_complete):
    assert (chaine_complete / "controle" / "RESULTAT_PHASE1.txt").is_file()
    assert (chaine_complete / "entrepot" / "manifeste.json").is_file()
    assert (chaine_complete / "dynproject3.duckdb").is_file()


# --- Option --depuis ------------------------------------------------------------------
def test_depuis_2_ne_relance_pas_la_phase_1(chaine_complete):
    """--depuis 2 : la phase 1 n'est pas relancée, les phases 2 et 3 le sont."""
    manifeste_phase1 = chaine_complete / "controle" / "manifeste.json"
    manifeste_phase2 = chaine_complete / "entrepot" / "manifeste.json"
    base = chaine_complete / "dynproject3.duckdb"
    avant = {chemin: date_de_modification(chemin) for chemin in (manifeste_phase1, manifeste_phase2, base)}
    assert lancer(chaine_complete, "--depuis", "2") == 0
    assert date_de_modification(manifeste_phase1) == avant[manifeste_phase1]
    assert date_de_modification(manifeste_phase2) != avant[manifeste_phase2]
    assert date_de_modification(base) != avant[base]


def test_depuis_3_recharge_seulement_la_base(chaine_complete):
    manifeste_phase2 = chaine_complete / "entrepot" / "manifeste.json"
    base = chaine_complete / "dynproject3.duckdb"
    avant_phase2, avant_base = date_de_modification(manifeste_phase2), date_de_modification(base)
    assert lancer(chaine_complete, "--depuis", "3") == 0
    assert date_de_modification(manifeste_phase2) == avant_phase2
    assert date_de_modification(base) != avant_base


# --- Refus et arrêts ------------------------------------------------------------------
def test_depuis_2_sans_phase_1_s_arrete(tmp_path, capsys):
    """Sans data/controle, la phase 2 refuse : la chaîne s'arrête et la phase 3 n'est pas lancée."""
    installer_jeu("api_petite_chaine", tmp_path / "brut")
    assert lancer(tmp_path, "--depuis", "2") == 1
    sortie = capsys.readouterr().out
    assert "lance d'abord la phase 1" in sortie
    assert "Échec de la phase 2" in sortie
    assert "=== Phase 3" not in sortie
    assert not (tmp_path / "dynproject3.duckdb").exists()


def test_donnees_absentes_refusees(tmp_path, capsys):
    assert lancer(tmp_path / "dossier_inexistant") == 1
    assert "n'existe pas" in capsys.readouterr().out


def test_data_brut_absent_arrete_la_phase_1(tmp_path, capsys):
    """Un dossier sans data/brut : la phase 1 refuse avant d'écrire quoi que ce soit."""
    assert lancer(tmp_path) == 1
    assert "Échec de la phase 1" in capsys.readouterr().out
    assert not (tmp_path / "controle").exists()


@pytest.mark.parametrize("valeur", ["0", "4", "deux", "-1"])
def test_depuis_invalide_refuse(tmp_path, valeur):
    with pytest.raises(SystemExit):
        lancer(tmp_path, "--depuis", valeur)


# --- Sécurité du script ---------------------------------------------------------------
def test_aucune_commande_systeme():
    """Le script appelle les phases en Python : pas de commande système, pas d'exécution de texte."""
    texte = (DOSSIER_PROJET / "lancer_chaine.py").read_text(encoding="utf-8")
    for interdit in ("subprocess", "os.system", "os.popen", "eval(", "exec(", "shell=True"):
        assert interdit not in texte, interdit
