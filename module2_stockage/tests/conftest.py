"""Deux jeux de test issus de la même simulation : un propre, un avec anomalies injectées."""
import datetime as dt
import shutil
import sys
from pathlib import Path

import pytest

MODULE2 = Path(__file__).resolve().parents[1]
MODULE1 = MODULE2.parent / "module1_creation_donnees"
sys.path[:0] = [str(MODULE2), str(MODULE1)]

from generateur.anomalies import injecter_anomalies  # noqa: E402  (module 1)
from generateur.config import Config  # noqa: E402
from generateur.generer import generer  # noqa: E402
from stockage.ingestion import charger  # noqa: E402

CONFIGURATION = Config(n_pharmacies=3, n_produits=300, n_assortiment=200, date_debut=dt.date(2025, 1, 1),
                       date_fin=dt.date(2025, 4, 30), seed=321, taille_lot=2)
DATE_EXTRACTION = dt.date(2025, 5, 2)
SILENCE = {"journal": lambda *_: None}


@pytest.fixture(scope="session")
def raw_propre(tmp_path_factory) -> Path:
    dossier = tmp_path_factory.mktemp("raw_propre")
    generer(CONFIGURATION, dossier, **SILENCE)
    return dossier


@pytest.fixture(scope="session")
def raw_sale(raw_propre, tmp_path_factory) -> Path:
    dossier = tmp_path_factory.mktemp("raw_sale") / "donnees"
    shutil.copytree(raw_propre, dossier)
    injecter_anomalies(dossier, multiplicateur=3.0, graine=7)      # taux x3 : assez d'anomalies sur un petit jeu
    return dossier


@pytest.fixture(scope="session")
def base_propre(raw_propre, tmp_path_factory) -> Path:
    chemin = tmp_path_factory.mktemp("base_propre") / "propre.duckdb"
    charger(raw_propre, chemin, date_extraction=DATE_EXTRACTION, **SILENCE)
    return chemin


@pytest.fixture(scope="session")
def base_sale(raw_sale, tmp_path_factory) -> Path:
    chemin = tmp_path_factory.mktemp("base_sale") / "sale.duckdb"
    charger(raw_sale, chemin, date_extraction=DATE_EXTRACTION, **SILENCE)
    return chemin
