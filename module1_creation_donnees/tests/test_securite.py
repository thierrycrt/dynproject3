"""Sécurité des scripts : écriture confinée, pas de suppression hors jeu généré, pas d'appel dangereux."""
import ast
from pathlib import Path

import pandas as pd
import pytest

import generate
from generateur.ecriture import Ecrivain

RACINE = Path(__file__).resolve().parents[1]
SOURCES = [*RACINE.glob("*.py"), *(RACINE / "generateur").glob("*.py")]


def test_refuse_dossier_non_vide_sans_force(tmp_path):
    (tmp_path / "perso.txt").write_text("à garder")
    with pytest.raises(SystemExit):
        generate.preparer_sortie(tmp_path, force=False)


def test_refuse_force_sur_dossier_non_genere(tmp_path):
    (tmp_path / "perso.txt").write_text("à garder")
    with pytest.raises(SystemExit):
        generate.preparer_sortie(tmp_path, force=True)
    assert (tmp_path / "perso.txt").exists()


def test_force_ne_supprime_que_les_dossiers_du_generateur(tmp_path):
    generate.preparer_sortie(tmp_path, force=False)
    (tmp_path / "ventes").mkdir()
    (tmp_path / "ventes" / "x.csv").write_text("a")
    (tmp_path / "notes_perso.md").write_text("à garder")
    generate.preparer_sortie(tmp_path, force=True)
    assert not (tmp_path / "ventes").exists()
    assert (tmp_path / "notes_perso.md").read_text() == "à garder"


def test_refuse_dossier_personnel():
    with pytest.raises(SystemExit):
        generate.preparer_sortie(Path.home(), force=True)


@pytest.mark.parametrize("theme,nom", [("..", "x"), ("ventes", "../../evil"), ("a/b", "x"), ("ventes", "")])
def test_ecrivain_refuse_chemins_suspects(tmp_path, theme, nom):
    with pytest.raises(ValueError):
        Ecrivain(tmp_path).ecrire(theme, nom, pd.DataFrame({"a": [1]}))


def test_arguments_invalides_refuses(tmp_path):
    with pytest.raises(SystemExit):
        generate.main(["--sortie", str(tmp_path / "o"), "--pharmacies", "-5"])


INTERDITS_APPELS = {"eval", "exec", "compile", "__import__"}
INTERDITS_MODULES = {"subprocess", "socket", "requests", "urllib", "http", "pickle", "ftplib", "telnetlib"}


@pytest.mark.parametrize("fichier", SOURCES, ids=lambda p: p.name)
def test_aucun_appel_dangereux(fichier):
    arbre = ast.parse(fichier.read_text(encoding="utf-8"))
    for n in ast.walk(arbre):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            assert n.func.id not in INTERDITS_APPELS, f"{fichier.name}: {n.func.id}"
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
            assert n.func.attr not in {"system", "popen"}, f"{fichier.name}: {n.func.attr}"
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            noms = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""]
            for m in noms:
                assert m.split(".")[0] not in INTERDITS_MODULES, f"{fichier.name}: import {m}"
