"""Sécurité du module 2 : chemins contrôlés, SQL paramétré, base jamais écrasée sans --force."""
import ast
import re
import shutil
from pathlib import Path

import duckdb
import pytest

import charger as cli
from stockage.ingestion import TABLES, ErreurIngestion, charger
from stockage.verification import verifier

RACINE = Path(__file__).resolve().parents[1]
SOURCES = [*RACINE.glob("*.py"), *(RACINE / "stockage").glob("*.py")]
SILENCE = {"journal": lambda *_: None}


def test_refuse_base_existante_sans_force(raw, base):
    avant = base.stat().st_mtime_ns
    with pytest.raises(ErreurIngestion):
        charger(raw, base, **SILENCE)
    assert base.stat().st_mtime_ns == avant


def test_force_reconstruit(raw, tmp_path):
    b = tmp_path / "b.duckdb"
    charger(raw, b, **SILENCE)
    charger(raw, b, force=True, **SILENCE)
    assert all(n == 0 for _, _, n in verifier(b))


@pytest.mark.parametrize("nom", ["base.db", "base.sqlite", "base"])
def test_refuse_mauvaise_extension(raw, tmp_path, nom):
    with pytest.raises(ErreurIngestion):
        charger(raw, tmp_path / nom, **SILENCE)


def test_refuse_base_dans_les_donnees_raw(raw):
    with pytest.raises(ErreurIngestion):
        charger(raw, raw / "ventes" / "x.duckdb", **SILENCE)


def test_refuse_dossier_qui_n_est_pas_un_jeu(tmp_path):
    with pytest.raises(ErreurIngestion):
        charger(tmp_path, tmp_path.parent / "x.duckdb", **SILENCE)


def test_chemin_avec_apostrophe_et_point_virgule(raw, tmp_path):
    """Les chemins sont passés en paramètres SQL : un nom piégé ne casse rien."""
    d = tmp_path / "l'essai; DROP TABLE produits; --"
    shutil.copytree(raw, d)
    b = tmp_path / "o'k.duckdb"
    charger(d, b, **SILENCE)
    con = duckdb.connect(str(b), read_only=True)
    assert con.execute("SELECT count(*) FROM produits").fetchone()[0] == 300
    con.close()


def test_verification_en_lecture_seule(base):
    avant = base.stat().st_mtime_ns
    verifier(base)
    assert base.stat().st_mtime_ns == avant


def test_noms_de_tables_internes_sans_caractere_dangereux():
    for table, dossier, motif in TABLES:
        assert re.fullmatch(r"[a-z_]+(\.[a-z_]+)?", table)


def test_cli_code_retour(raw, tmp_path):
    assert cli.main(["--donnees", str(raw), "--base", str(tmp_path / "c.duckdb")]) == 0
    assert cli.main(["--donnees", str(raw), "--base", str(tmp_path / "c.duckdb")]) == 1      # existe déjà


INTERDITS_APPELS = {"eval", "exec", "compile", "__import__"}
INTERDITS_MODULES = {"subprocess", "socket", "requests", "urllib", "http", "pickle", "ftplib"}


@pytest.mark.parametrize("fichier", SOURCES, ids=lambda p: p.name)
def test_aucun_appel_dangereux(fichier):
    for n in ast.walk(ast.parse(fichier.read_text(encoding="utf-8"))):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            assert n.func.id not in INTERDITS_APPELS
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
            assert n.func.attr not in {"system", "popen"}
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            for m in ([a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""]):
                assert m.split(".")[0] not in INTERDITS_MODULES
