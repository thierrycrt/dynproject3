"""Rapport complet, autonome et sûr ; règles de code du projet respectées."""
import ast
import shutil
from pathlib import Path

import duckdb
import pandas as pd
import pytest

import analyser
from statistiques.rapport import construire_rapport

DOSSIER_MODULE = Path(__file__).resolve().parents[1]
FICHIERS_SOURCE = [*DOSSIER_MODULE.glob("*.py"), *(DOSSIER_MODULE / "statistiques").glob("*.py")]
TITRES_ATTENDUS = ["Ventes dans le temps", "Pharmacies", "Produits", "Stocks", "Achats et fournisseurs",
                   "Têtes de gondole"]


@pytest.fixture(scope="module")
def rapport(base_test, tmp_path_factory):
    dossier = tmp_path_factory.mktemp("rapport")
    return construire_rapport(base_test, dossier)


def test_rapport_contient_toutes_les_sections(rapport):
    contenu = rapport.read_text(encoding="utf-8")
    for titre in TITRES_ATTENDUS:
        assert titre in contenu
    assert contenu.count("data:image/png;base64,") == 9


def test_rapport_autonome_sans_script_ni_ressource_externe(rapport):
    contenu = rapport.read_text(encoding="utf-8").lower()
    assert "<script" not in contenu and "http://" not in contenu and "https://" not in contenu


def test_tableaux_csv_lisibles(rapport):
    fichiers = sorted((rapport.parent / "tableaux").glob("*.csv"))
    assert len(fichiers) == 17
    for fichier in fichiers:
        assert len(pd.read_csv(fichier, sep=";", decimal=",")) > 0, fichier.name


def test_textes_de_la_base_echappes(base_test, tmp_path):
    copie = tmp_path / "piegee.duckdb"
    shutil.copy(base_test, copie)
    connexion = duckdb.connect(str(copie))
    connexion.execute("UPDATE produits SET libelle = '<script>alert(1)</script>'")
    connexion.close()
    contenu = construire_rapport(copie, tmp_path / "sortie").read_text(encoding="utf-8")
    assert "<script>" not in contenu and "&lt;script&gt;" in contenu


def test_base_non_modifiee(base_test, tmp_path):
    date_avant = base_test.stat().st_mtime_ns
    construire_rapport(base_test, tmp_path)
    assert base_test.stat().st_mtime_ns == date_avant


def test_cli_refuse_d_ecraser_sans_force(base_test, tmp_path):
    arguments = ["--base", str(base_test), "--sortie", str(tmp_path / "r")]
    assert analyser.main(arguments) == 0
    with pytest.raises(SystemExit):
        analyser.main(arguments)
    assert analyser.main(arguments + ["--force"]) == 0


def test_force_ne_supprime_que_les_fichiers_du_rapport(base_test, tmp_path):
    (tmp_path / "mes_notes.txt").write_text("à garder", encoding="utf-8")
    analyser.main(["--base", str(base_test), "--sortie", str(tmp_path)])
    analyser.main(["--base", str(base_test), "--sortie", str(tmp_path), "--force"])
    assert (tmp_path / "mes_notes.txt").read_text(encoding="utf-8") == "à garder"


def test_cli_refuse_base_invalide(tmp_path):
    with pytest.raises(SystemExit):
        analyser.main(["--base", str(tmp_path / "absente.duckdb"), "--sortie", str(tmp_path / "r")])


APPELS_INTERDITS = {"eval", "exec", "compile", "__import__"}
MODULES_INTERDITS = {"subprocess", "socket", "requests", "urllib", "http", "pickle", "ftplib"}


@pytest.mark.parametrize("fichier", FICHIERS_SOURCE, ids=lambda chemin: chemin.name)
def test_aucun_appel_dangereux(fichier):
    for noeud in ast.walk(ast.parse(fichier.read_text(encoding="utf-8"))):
        if isinstance(noeud, ast.Call) and isinstance(noeud.func, ast.Name):
            assert noeud.func.id not in APPELS_INTERDITS
        if isinstance(noeud, ast.Call) and isinstance(noeud.func, ast.Attribute):
            assert noeud.func.attr not in {"system", "popen"}
        if isinstance(noeud, (ast.Import, ast.ImportFrom)):
            noms = [alias.name for alias in noeud.names] if isinstance(noeud, ast.Import) else [noeud.module or ""]
            for nom in noms:
                assert nom.split(".")[0] not in MODULES_INTERDITS


@pytest.mark.parametrize("fichier", [*FICHIERS_SOURCE, *DOSSIER_MODULE.glob("tests/*.py")], ids=lambda chemin: chemin.name)
def test_pas_de_variable_d_une_seule_lettre(fichier):
    """Règle du projet : des noms de variables compréhensibles, pas des lettres."""
    noms_trop_courts = set()
    for noeud in ast.walk(ast.parse(fichier.read_text(encoding="utf-8"))):
        if isinstance(noeud, ast.Name) and isinstance(noeud.ctx, ast.Store) and len(noeud.id) == 1 and noeud.id != "_":
            noms_trop_courts.add(noeud.id)
        if isinstance(noeud, ast.arg) and len(noeud.arg) == 1 and noeud.arg != "_":
            noms_trop_courts.add(noeud.arg)
    assert not noms_trop_courts, f"variables d'une lettre : {sorted(noms_trop_courts)}"
