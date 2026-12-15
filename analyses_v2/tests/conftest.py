"""Préparation des tests.

- Permet de lancer pytest sans avoir installé le paquet (pip install -e .).
- Adaptation V3 : construit un petit jeu de données avec les phases 0, 1 et 2 de la V3,
  dans un dossier temporaire. Les variables d'environnement pointent dessus AVANT l'import
  de dynproject : config.py lit les chemins au moment de l'import.
"""
import datetime as dt
import os
import sys
import tempfile
from pathlib import Path

import pytest

DOSSIER_ANALYSES_V2 = Path(__file__).resolve().parents[1]
DOSSIER_PROJET = DOSSIER_ANALYSES_V2.parent
sys.path.insert(0, str(DOSSIER_ANALYSES_V2 / "src"))
for sous_dossier in ("phase0_construction_donnees", "phase1_extraction_controle", "phase2_transformation"):
    sys.path.insert(0, str(DOSSIER_PROJET / sous_dossier))

# Les tests (et les scripts qu'ils lancent) n'écrivent pas dans le suivi MLflow du projet.
os.environ["DYNPROJECT_MLFLOW"] = "0"

# Dossier de données des tests : créé une fois, supprimé par le système (dossier temporaire).
DOSSIER_DONNEES_TEST = Path(tempfile.mkdtemp(prefix="analyses_v2_tests_"))
os.environ["DYNPROJECT_CONTROLE"] = str(DOSSIER_DONNEES_TEST / "controle")
os.environ["DYNPROJECT_ENTREPOT"] = str(DOSSIER_DONNEES_TEST / "entrepot")
os.environ["DYNPROJECT_SORTIE_V2"] = str(DOSSIER_DONNEES_TEST / "analyses_v2")

from construction.orchestration import construire_jeu_de_donnees  # noqa: E402  (phase 0)
from construction.parametres import Parametres  # noqa: E402  (phase 0)
from controle.orchestration import executer_phase1  # noqa: E402  (phase 1)
from transformation.execution import executer_phase2  # noqa: E402  (phase 2)

# Petit jeu : 3 pharmacies + la pharmacie test, 16 mois (assez pour 52 semaines d'analyse).
PARAMETRES_ESSAI = Parametres(nombre_pharmacies=3, nombre_produits_catalogue=300, nombre_produits_par_pharmacie=200,
                              date_debut=dt.date(2024, 12, 1), date_fin=dt.date(2026, 3, 31), graine_aleatoire=7)


def sans_message(message: str) -> None:
    """Remplace print pendant les tests."""


@pytest.fixture(scope="session")
def donnees_v3() -> Path:
    """Dossier data/ de la V3 : brut (phase 0), controle (phase 1), entrepot (phase 2)."""
    if not (DOSSIER_DONNEES_TEST / "entrepot" / "etoile").is_dir():
        construire_jeu_de_donnees(PARAMETRES_ESSAI, DOSSIER_DONNEES_TEST / "brut", afficher=sans_message)
        executer_phase1(DOSSIER_DONNEES_TEST / "brut", DOSSIER_DONNEES_TEST / "controle", dt.date(2026, 4, 15),
                        afficher=sans_message)
        executer_phase2(DOSSIER_DONNEES_TEST / "controle", DOSSIER_DONNEES_TEST / "entrepot", afficher=sans_message)
    return DOSSIER_DONNEES_TEST
