"""Prépare un petit jeu de test : données du module 1, chargées en base par le module 2."""
import datetime as dt
import sys
from pathlib import Path

import pytest

MODULE3 = Path(__file__).resolve().parents[1]
RACINE_DEPOT = MODULE3.parent
sys.path[:0] = [str(MODULE3), str(RACINE_DEPOT / "module2_stockage"), str(RACINE_DEPOT / "module1_creation_donnees")]

from generateur.config import Config  # noqa: E402  (module 1)
from generateur.generer import generer  # noqa: E402
from stockage.ingestion import charger  # noqa: E402  (module 2)

CONFIGURATION_TEST = Config(n_pharmacies=3, n_produits=300, n_assortiment=200, date_debut=dt.date(2025, 1, 1),
                            date_fin=dt.date(2025, 6, 30), seed=555, taille_lot=3)


@pytest.fixture(scope="session")
def base_test(tmp_path_factory) -> Path:
    dossier_raw = tmp_path_factory.mktemp("raw")
    generer(CONFIGURATION_TEST, dossier_raw, journal=lambda *_: None)
    chemin_base = tmp_path_factory.mktemp("base") / "test.duckdb"
    charger(dossier_raw, chemin_base, journal=lambda *_: None)
    return chemin_base
