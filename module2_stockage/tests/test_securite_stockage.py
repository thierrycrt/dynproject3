"""Sécurité du module 2 : chemins contrôlés, SQL paramétré, base jamais écrasée sans --force, règles de code."""
import ast
import re
import shutil
from pathlib import Path

import duckdb
import pytest
from conftest import DATE_EXTRACTION, SILENCE

import charger as ligne_de_commande
from stockage.ingestion import ErreurIngestion, charger, rejouer
from stockage.regles import TABLES
from stockage.verification import verifier

DOSSIER_MODULE = Path(__file__).resolve().parents[1]
FICHIERS_SOURCE = [*DOSSIER_MODULE.glob("*.py"), *(DOSSIER_MODULE / "stockage").glob("*.py")]


def test_refuse_base_existante_sans_force(raw_propre, base_propre):
    date_avant = base_propre.stat().st_mtime_ns
    with pytest.raises(ErreurIngestion):
        charger(raw_propre, base_propre, **SILENCE)
    assert base_propre.stat().st_mtime_ns == date_avant


def test_force_reconstruit(raw_propre, tmp_path):
    base = tmp_path / "b.duckdb"
    charger(raw_propre, base, date_extraction=DATE_EXTRACTION, **SILENCE)
    charger(raw_propre, base, force=True, date_extraction=DATE_EXTRACTION, **SILENCE)
    assert all(nombre == 0 for _, _, nombre in verifier(base))


@pytest.mark.parametrize("nom", ["base.db", "base.sqlite", "base"])
def test_refuse_mauvaise_extension(raw_propre, tmp_path, nom):
    with pytest.raises(ErreurIngestion):
        charger(raw_propre, tmp_path / nom, **SILENCE)


def test_refuse_base_dans_les_donnees_raw(raw_propre):
    with pytest.raises(ErreurIngestion):
        charger(raw_propre, raw_propre / "ventes" / "x.duckdb", **SILENCE)


def test_refuse_dossier_qui_n_est_pas_un_jeu(tmp_path):
    with pytest.raises(ErreurIngestion):
        charger(tmp_path, tmp_path.parent / "x.duckdb", **SILENCE)


def test_rejouer_refuse_base_absente(tmp_path):
    with pytest.raises(ErreurIngestion):
        rejouer(tmp_path / "absente.duckdb", **SILENCE)


def test_chemin_avec_apostrophe_et_point_virgule(raw_propre, tmp_path):
    """Les chemins ne sont jamais collés dans le SQL : un nom piégé ne casse rien."""
    dossier = tmp_path / "l'essai; DROP TABLE produits; --"
    shutil.copytree(raw_propre, dossier)
    base = tmp_path / "o'k.duckdb"
    charger(dossier, base, date_extraction=DATE_EXTRACTION, **SILENCE)
    connexion = duckdb.connect(str(base), read_only=True)
    assert connexion.execute("SELECT count(*) FROM produits").fetchall()[0][0] == 300
    connexion.close()


def test_verification_en_lecture_seule(base_propre):
    date_avant = base_propre.stat().st_mtime_ns
    verifier(base_propre)
    assert base_propre.stat().st_mtime_ns == date_avant


def test_noms_de_tables_internes_sans_caractere_dangereux():
    for configuration in TABLES:
        assert re.fullmatch(r"[a-z_]+(\.[a-z_]+)?", configuration.table)


def test_cli_code_retour(raw_propre, tmp_path):
    arguments = ["--donnees", str(raw_propre), "--base", str(tmp_path / "c.duckdb"),
                 "--date-extraction", DATE_EXTRACTION.isoformat()]
    assert ligne_de_commande.main(arguments) == 0
    assert (tmp_path / "rapport_qualite.html").is_file()
    assert ligne_de_commande.main(arguments) == 1                          # existe déjà
    assert ligne_de_commande.main(["--base", str(tmp_path / "c.duckdb"), "--rejouer",
                                   "--date-extraction", DATE_EXTRACTION.isoformat()]) == 0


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
