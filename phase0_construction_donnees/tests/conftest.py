"""Préparation commune des tests : un petit jeu construit une seule fois."""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import pytest

DOSSIER_PHASE0 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DOSSIER_PHASE0))

from construction.orchestration import construire_jeu_de_donnees  # noqa: E402
from construction.parametres import Parametres  # noqa: E402

# Petit jeu : 2 pharmacies + la pharmacie test, 300 produits, 1 an.
PARAMETRES_ESSAI = Parametres(nombre_pharmacies=2, nombre_produits_catalogue=300, nombre_produits_par_pharmacie=200,
                              date_debut=dt.date(2025, 1, 1), date_fin=dt.date(2025, 12, 31), graine_aleatoire=7)


@pytest.fixture(scope="session")
def jeu_essai(tmp_path_factory) -> Path:
    """Construit le petit jeu une fois pour toute la session de tests."""
    dossier = tmp_path_factory.mktemp("jeu_essai")
    construire_jeu_de_donnees(PARAMETRES_ESSAI, dossier, afficher=lambda message: None)
    return dossier
