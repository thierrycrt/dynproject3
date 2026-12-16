"""Préparation des tests de l'API : chaîne complète sur un petit jeu, dans un dossier data/ temporaire."""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

DOSSIER_API = Path(__file__).resolve().parents[1]
DOSSIER_PROJET = DOSSIER_API.parent
for sous_dossier in ("donnees_essai", "phase1_extraction_controle", "phase2_transformation",
                     "phase3_chargement_affichage"):
    sys.path.insert(0, str(DOSSIER_PROJET / sous_dossier))
sys.path.insert(0, str(DOSSIER_PROJET))

from api.application import creer_application  # noqa: E402
from api.reglages import Reglages, lire_cles  # noqa: E402
from chargement.chargement import charger_base  # noqa: E402  (phase 3)
from donnees_essai import installer_jeu  # noqa: E402  (jeux d'essai déjà faits)
from controle.orchestration import executer_phase1  # noqa: E402  (phase 1)
from transformation.execution import executer_phase2  # noqa: E402  (phase 2)

CLE_EXECUTION = "cle-execution-de-test-1234567890"
CLE_LECTURE = "cle-lecture-de-test-0987654321"
# Jeu d'essai « api » : 3 pharmacies + test, année 2025, avec erreurs.


def sans_message(message: str) -> None:
    """Remplace print pendant les tests."""


@pytest.fixture(scope="session")
def dossier_donnees(tmp_path_factory) -> Path:
    """Un dossier data/ complet, comme sur le poste de l'utilisateur."""
    donnees = tmp_path_factory.mktemp("data")
    installer_jeu("api", donnees / "brut")
    executer_phase1(donnees / "brut", donnees / "controle", dt.date(2026, 1, 15), afficher=sans_message)
    executer_phase2(donnees / "controle", donnees / "entrepot", afficher=sans_message)
    charger_base(donnees / "entrepot", donnees / "controle", donnees / "dynproject3.duckdb", afficher=sans_message)
    return donnees


def creer_reglages(dossier: Path) -> Reglages:
    return Reglages(dossier_donnees=dossier,
                    cles=lire_cles(f"thierry:execution:{CLE_EXECUTION},front:lecture:{CLE_LECTURE}"))


@pytest.fixture(scope="session")
def client(dossier_donnees) -> TestClient:
    return TestClient(creer_application(creer_reglages(dossier_donnees)))


@pytest.fixture(scope="session")
def lecture() -> dict:
    return {"X-API-Key": CLE_LECTURE}


@pytest.fixture(scope="session")
def execution() -> dict:
    return {"X-API-Key": CLE_EXECUTION}
