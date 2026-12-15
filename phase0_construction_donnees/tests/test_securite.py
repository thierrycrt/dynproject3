"""Tests de sécurité : pas de code dangereux, écriture confinée au dossier de sortie."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

import construire_donnees
from conftest import DOSSIER_PHASE0

# Ce que le code de la phase 0 ne doit jamais utiliser.
MOTS_INTERDITS = [
    r"\beval\(", r"\bexec\(", r"(?<![\w.])compile\(", r"__import__", r"\bpickle\b", r"\bmarshal\b", r"\bsubprocess\b",
    r"os\.system", r"os\.popen", r"\bsocket\b", r"\burllib\b", r"\brequests\b", r"\bhttp\.client\b",
    r"base64", r"codecs\.decode",
]


def fichiers_python():
    return [fichier for fichier in DOSSIER_PHASE0.rglob("*.py") if "tests" not in fichier.parts]


def test_aucun_code_dangereux_ni_cache():
    for fichier in fichiers_python():
        texte = fichier.read_text(encoding="utf-8")
        for motif in MOTS_INTERDITS:
            assert not re.search(motif, texte), f"{motif} trouvé dans {fichier.name}"


def test_aucun_fichier_cache_dans_le_code():
    caches = [chemin for chemin in DOSSIER_PHASE0.rglob(".*") if "__pycache__" not in chemin.parts
              and ".pytest_cache" not in chemin.parts]
    assert caches == []


def test_refuse_un_dossier_non_vide(tmp_path):
    (tmp_path / "document_important.txt").write_text("à garder")
    with pytest.raises(SystemExit):
        construire_donnees.preparer_dossier_sortie(tmp_path, remplacer=False)
    assert (tmp_path / "document_important.txt").exists()


def test_remplacer_refuse_sans_fichier_temoin(tmp_path):
    (tmp_path / "document_important.txt").write_text("à garder")
    with pytest.raises(SystemExit):
        construire_donnees.preparer_dossier_sortie(tmp_path, remplacer=True)
    assert (tmp_path / "document_important.txt").exists()


def test_remplacer_ne_supprime_que_les_dossiers_du_script(tmp_path):
    construire_donnees.preparer_dossier_sortie(tmp_path, remplacer=False)
    (tmp_path / "ventes").mkdir()
    (tmp_path / "ventes" / "ancien.csv").write_text("x")
    (tmp_path / "mes_notes.txt").write_text("à garder")
    construire_donnees.preparer_dossier_sortie(tmp_path, remplacer=True)
    assert not (tmp_path / "ventes").exists()
    assert (tmp_path / "mes_notes.txt").exists()


def test_refuse_le_dossier_personnel():
    with pytest.raises(SystemExit):
        construire_donnees.preparer_dossier_sortie(Path.home(), remplacer=True)


def test_parametre_invalide_arrete_avant_ecriture(tmp_path):
    sortie = tmp_path / "sortie"
    with pytest.raises(SystemExit):
        construire_donnees.main(["--sortie", str(sortie), "--pharmacies", "-3"])
    assert not sortie.exists()
