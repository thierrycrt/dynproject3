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
sys.path.insert(0, str(DOSSIER_PROJET / "phase0_construction_donnees"))

from construction.erreurs import injecter_erreurs  # noqa: E402  (phase 0)
from construction.orchestration import construire_jeu_de_donnees  # noqa: E402  (phase 0)
from construction.parametres import Parametres  # noqa: E402  (phase 0)
from controle.orchestration import executer_phase1  # noqa: E402  (phase 1)
from transformation.execution import executer_phase2  # noqa: E402  (phase 2)

# 6 pharmacies sur 2 ans : assez de témoins pour mesurer l'effet des têtes de gondole.
PARAMETRES_ESSAI = Parametres(nombre_pharmacies=6, nombre_produits_catalogue=300, nombre_produits_par_pharmacie=200,
                              date_debut=dt.date(2024, 1, 1), date_fin=dt.date(2025, 12, 31), graine_aleatoire=5)


def sans_message(message: str) -> None:
    """Remplace print pendant les tests."""


@pytest.fixture(scope="session")
def chaine(tmp_path_factory) -> dict[str, Path]:
    """Dossiers source (phase 0), controle (phase 1) et entrepot (phase 2)."""
    racine = tmp_path_factory.mktemp("chaine")
    source, controle, entrepot = racine / "source", racine / "controle", racine / "entrepot"
    construire_jeu_de_donnees(PARAMETRES_ESSAI, source, afficher=sans_message)
    injecter_erreurs(source, multiplicateur=1.0, graine=5)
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
