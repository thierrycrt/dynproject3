import datetime as dt
import sys
from pathlib import Path

import pytest

MODULE2 = Path(__file__).resolve().parents[1]
MODULE1 = MODULE2.parent / "module1_creation_donnees"
sys.path[:0] = [str(MODULE2), str(MODULE1)]

from generateur.config import Config  # noqa: E402  (module 1)
from generateur.generer import generer  # noqa: E402
from stockage.ingestion import charger  # noqa: E402

CFG = Config(n_pharmacies=3, n_produits=300, n_assortiment=200, date_debut=dt.date(2025, 1, 1),
             date_fin=dt.date(2025, 4, 30), seed=321, taille_lot=2)


@pytest.fixture(scope="session")
def raw(tmp_path_factory) -> Path:
    d = tmp_path_factory.mktemp("raw")
    generer(CFG, d, journal=lambda *_: None)
    return d


@pytest.fixture(scope="session")
def base(raw, tmp_path_factory) -> Path:
    b = tmp_path_factory.mktemp("base") / "test.duckdb"
    charger(raw, b, journal=lambda *_: None)
    return b
