"""Préparation des tests : chaîne phase 0 -> 1 -> 2 -> chargement, sur un petit jeu, faite une fois."""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import pytest

DOSSIER_PHASE3 = Path(__file__).resolve().parents[1]
DOSSIER_PROJET = DOSSIER_PHASE3.parent
sys.path.insert(0, str(DOSSIER_PHASE3))
sys.path.insert(0, str(DOSSIER_PROJET / "phase2_transformation"))
sys.path.insert(0, str(DOSSIER_PROJET / "phase1_extraction_controle"))
sys.path.insert(0, str(DOSSIER_PROJET / "phase0_construction_donnees"))

from chargement.chargement import charger_base  # noqa: E402  (phase 3)
from construction.erreurs import injecter_erreurs  # noqa: E402  (phase 0)
from construction.orchestration import construire_jeu_de_donnees  # noqa: E402  (phase 0)
from construction.parametres import Parametres  # noqa: E402  (phase 0)
from controle.orchestration import executer_phase1  # noqa: E402  (phase 1)
from transformation.execution import executer_phase2  # noqa: E402  (phase 2)

PARAMETRES_ESSAI = Parametres(nombre_pharmacies=3, nombre_produits_catalogue=300, nombre_produits_par_pharmacie=200,
                              date_debut=dt.date(2025, 1, 1), date_fin=dt.date(2025, 12, 31), graine_aleatoire=3)


def sans_message(message: str) -> None:
    """Remplace print pendant les tests."""


@pytest.fixture(scope="session")
def chaine(tmp_path_factory) -> dict[str, Path]:
    racine = tmp_path_factory.mktemp("chaine")
    dossiers = {nom: racine / nom for nom in ("source", "controle", "entrepot")}
    dossiers["base"] = racine / "dynproject3.duckdb"
    construire_jeu_de_donnees(PARAMETRES_ESSAI, dossiers["source"], afficher=sans_message)
    injecter_erreurs(dossiers["source"], multiplicateur=1.0, graine=3)
    executer_phase1(dossiers["source"], dossiers["controle"], dt.date(2026, 1, 15), afficher=sans_message)
    executer_phase2(dossiers["controle"], dossiers["entrepot"], afficher=sans_message)
    charger_base(dossiers["entrepot"], dossiers["controle"], dossiers["base"], afficher=sans_message)
    return dossiers
