"""Préparation des tests : chaîne complète phase 0 -> phase 1 -> phase 2 sur un petit jeu, faite une fois."""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import duckdb
import pytest

DOSSIER_PHASE2 = Path(__file__).resolve().parents[1]
DOSSIER_PROJET = DOSSIER_PHASE2.parent
sys.path.insert(0, str(DOSSIER_PHASE2))
sys.path.insert(0, str(DOSSIER_PROJET / "phase1_extraction_controle"))
sys.path.insert(0, str(DOSSIER_PROJET / "donnees_essai"))

from donnees_essai import installer_jeu  # noqa: E402  (jeux d'essai déjà faits)
from controle.orchestration import executer_phase1  # noqa: E402  (phase 1)
from transformation.execution import executer_phase2  # noqa: E402  (phase 2)

# Jeu d'essai « phase2 » : 6 pharmacies sur 2 ans, assez de témoins pour mesurer l'effet des têtes de gondole.


def sans_message(message: str) -> None:
    """Remplace print pendant les tests."""


@pytest.fixture(scope="session")
def chaine(tmp_path_factory) -> dict[str, Path]:
    """Dossiers source (jeu d'essai), controle (phase 1) et entrepot (phase 2)."""
    racine = tmp_path_factory.mktemp("chaine")
    source, controle, entrepot = racine / "source", racine / "controle", racine / "entrepot"
    installer_jeu("phase2", source)
    executer_phase1(source, controle, dt.date(2026, 1, 15), afficher=sans_message)
    executer_phase2(controle, entrepot, afficher=sans_message)
    return {"source": source, "controle": controle, "entrepot": entrepot}


@pytest.fixture(scope="session")
def requete(chaine):
    """Exécute une requête SQL sur les fichiers Parquet produits. Les tables s'appellent comme les fichiers."""
    connexion = duckdb.connect()
    for fichier in sorted(chaine["entrepot"].rglob("*.parquet")):
        connexion.read_parquet(str(fichier)).create(fichier.stem)

    def executer(texte_sql: str):
        return connexion.sql(texte_sql).fetchall()

    yield executer
    connexion.close()
