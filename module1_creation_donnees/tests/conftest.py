import datetime as dt
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from generateur.config import Config  # noqa: E402
from generateur.generer import generer  # noqa: E402

# petit jeu rapide (~2 s) : pharmacie test + 3 pharmacies, 4 mois
CFG_TEST = Config(n_pharmacies=3, n_produits=300, n_assortiment=200, date_debut=dt.date(2025, 1, 1),
                  date_fin=dt.date(2025, 4, 30), seed=123, taille_lot=2)


@pytest.fixture(scope="session")
def jeu(tmp_path_factory) -> Path:
    sortie = tmp_path_factory.mktemp("jeu")
    generer(CFG_TEST, sortie, journal=lambda *_: None)
    return sortie
