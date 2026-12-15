"""Préparation des tests : deux petits jeux de la phase 0 (propre et avec erreurs), contrôlés une fois."""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import pytest

DOSSIER_PHASE1 = Path(__file__).resolve().parents[1]
DOSSIER_PHASE0 = DOSSIER_PHASE1.parent / "phase0_construction_donnees"
sys.path.insert(0, str(DOSSIER_PHASE1))
sys.path.insert(0, str(DOSSIER_PHASE0))

from construction.erreurs import injecter_erreurs  # noqa: E402  (phase 0)
from construction.orchestration import construire_jeu_de_donnees  # noqa: E402  (phase 0)
from construction.parametres import Parametres  # noqa: E402  (phase 0)
from controle.orchestration import executer_phase1  # noqa: E402  (phase 1)

PARAMETRES_ESSAI = Parametres(nombre_pharmacies=2, nombre_produits_catalogue=300, nombre_produits_par_pharmacie=200,
                              date_debut=dt.date(2025, 1, 1), date_fin=dt.date(2025, 12, 31), graine_aleatoire=11)
DATE_EXTRACTION = dt.date(2026, 1, 15)


def sans_message(message: str) -> None:
    """Remplace print pendant les tests."""


@pytest.fixture(scope="session")
def jeu_propre(tmp_path_factory) -> Path:
    dossier = tmp_path_factory.mktemp("source_propre")
    construire_jeu_de_donnees(PARAMETRES_ESSAI, dossier, afficher=sans_message)
    return dossier


@pytest.fixture(scope="session")
def jeu_avec_erreurs(tmp_path_factory) -> Path:
    dossier = tmp_path_factory.mktemp("source_erreurs")
    construire_jeu_de_donnees(PARAMETRES_ESSAI, dossier, afficher=sans_message)
    injecter_erreurs(dossier, multiplicateur=2.0, graine=11)
    return dossier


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
