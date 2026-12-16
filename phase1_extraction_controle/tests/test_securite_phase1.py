"""Tests de sécurité de la phase 1."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

import extraire_et_controler
from conftest import DATE_EXTRACTION, DOSSIER_PHASE1, sans_message
from controle.orchestration import executer_phase1

MOTS_INTERDITS = [
    r"\beval\(", r"\bexec\(", r"(?<![\w.])compile\(", r"__import__", r"\bpickle\b", r"\bmarshal\b",
    r"\bsubprocess\b", r"os\.system", r"os\.popen", r"\bsocket\b", r"\burllib\b", r"\brequests\b", r"base64",
]


def test_aucun_code_dangereux():
    for fichier in DOSSIER_PHASE1.rglob("*.py"):
        if "tests" in fichier.parts:
            continue
        texte = fichier.read_text(encoding="utf-8")
        for motif in MOTS_INTERDITS:
            assert not re.search(motif, texte), f"{motif} trouvé dans {fichier.name}"


def test_aucun_fichier_cache():
    caches = [chemin for chemin in DOSSIER_PHASE1.rglob(".*")
              if "__pycache__" not in chemin.parts and ".pytest_cache" not in chemin.parts]
    assert caches == []


def test_la_phase1_ne_lit_pas_la_verite_terrain():
    for fichier in (DOSSIER_PHASE1 / "controle").glob("*.py"):
        texte = fichier.read_text(encoding="utf-8")
        assert "erreurs_injectees" not in texte and "effet_reel" not in texte, fichier.name


def test_refuse_une_sortie_dans_la_source(jeu_propre):
    with pytest.raises(SystemExit):
        extraire_et_controler.verifier_dossiers(jeu_propre, jeu_propre / "controle", remplacer=False)
    assert not (jeu_propre / "controle").exists()


def test_refuse_une_source_dans_la_sortie(jeu_propre):
    with pytest.raises(SystemExit):
        extraire_et_controler.verifier_dossiers(jeu_propre, jeu_propre.parent, remplacer=True)


def test_refuse_un_dossier_non_vide_sans_temoin(jeu_propre, tmp_path):
    (tmp_path / "important.txt").write_text("à garder")
    with pytest.raises(SystemExit):
        extraire_et_controler.verifier_dossiers(jeu_propre, tmp_path, remplacer=True)
    assert (tmp_path / "important.txt").exists()


def test_remplacer_garde_les_autres_fichiers(jeu_propre, tmp_path):
    sortie = tmp_path / "sortie"
    extraire_et_controler.verifier_dossiers(jeu_propre, sortie, remplacer=False)
    (sortie / "propre").mkdir()
    (sortie / "mes_notes.txt").write_text("à garder")
    extraire_et_controler.verifier_dossiers(jeu_propre, sortie, remplacer=True)
    assert not (sortie / "propre").exists()
    assert (sortie / "mes_notes.txt").exists()


def test_refuse_une_source_qui_n_est_pas_un_jeu(tmp_path):
    with pytest.raises(SystemExit):
        extraire_et_controler.verifier_dossiers(tmp_path, tmp_path.parent / "sortie_x", remplacer=False)


def test_refuse_le_dossier_personnel(jeu_propre):
    with pytest.raises(SystemExit):
        extraire_et_controler.verifier_dossiers(jeu_propre, Path.home(), remplacer=True)


def test_colonne_manquante_arrete_le_traitement(jeu_propre, tmp_path):
    import shutil
    copie = tmp_path / "source"
    shutil.copytree(jeu_propre, copie)
    fournisseurs = copie / "referentiels" / "fournisseurs.csv"
    lignes = fournisseurs.read_text(encoding="utf-8").splitlines()
    lignes = [";".join(ligne.split(";")[:-1]) for ligne in lignes]       # on retire une colonne
    fournisseurs.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="colonnes manquantes"):
        executer_phase1(copie, tmp_path / "sortie", DATE_EXTRACTION, afficher=sans_message)
