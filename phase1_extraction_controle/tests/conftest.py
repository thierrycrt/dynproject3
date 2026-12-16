"""Préparation des tests : deux petits jeux d'essai déjà faits (propre et avec erreurs), contrôlés une fois."""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import pytest

DOSSIER_PHASE1 = Path(__file__).resolve().parents[1]
DOSSIER_JEUX = DOSSIER_PHASE1.parent / "donnees_essai"
sys.path.insert(0, str(DOSSIER_PHASE1))
sys.path.insert(0, str(DOSSIER_JEUX))

from donnees_essai import installer_jeu  # noqa: E402  (jeux d'essai déjà faits)
from controle.orchestration import executer_phase1  # noqa: E402  (phase 1)

# Jeux d'essai : 2 pharmacies + test, 300 produits, année 2025 (voir donnees_essai/README.md).
DATE_EXTRACTION = dt.date(2026, 1, 15)


def sans_message(message: str) -> None:
    """Remplace print pendant les tests."""


@pytest.fixture(scope="session")
def jeu_propre(tmp_path_factory) -> Path:
    return installer_jeu("phase1_propre", tmp_path_factory.mktemp("source_propre"))


@pytest.fixture(scope="session")
def jeu_avec_erreurs(tmp_path_factory) -> Path:
    return installer_jeu("phase1_erreurs", tmp_path_factory.mktemp("source_erreurs"))


@pytest.fixture(scope="session")
def controle_propre(jeu_propre, tmp_path_factory) -> Path:
    sortie = tmp_path_factory.mktemp("controle_propre")
    executer_phase1(jeu_propre, sortie, DATE_EXTRACTION, afficher=sans_message)
    return sortie


@pytest.fixture(scope="session")
def controle_erreurs(jeu_avec_erreurs, tmp_path_factory) -> Path:
    sortie = tmp_path_factory.mktemp("controle_erreurs")
    executer_phase1(jeu_avec_erreurs, sortie, DATE_EXTRACTION, afficher=sans_message)
    return sortie
