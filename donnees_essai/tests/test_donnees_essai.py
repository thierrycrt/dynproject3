"""Tests des jeux d'essai : archives intactes, contenu attendu, décompression sans risque."""
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import donnees_essai  # noqa: E402


@pytest.mark.parametrize("nom", donnees_essai.JEUX)
def test_chaque_jeu_s_installe(nom, tmp_path):
    dossier = donnees_essai.installer_jeu(nom, tmp_path / nom)
    for fichier in ("manifeste.json", "referentiels/pharmacies.csv", "referentiels/produits.csv"):
        assert (dossier / fichier).is_file(), fichier
    assert list((dossier / "ventes").glob("manquants_*.csv"))
    # Les jeux avec erreurs portent le journal des erreurs injectées (vérité terrain de la phase 1).
    avec_erreurs = (dossier / "_verite_terrain" / "erreurs_injectees.csv").is_file()
    assert avec_erreurs == (nom != "phase1_propre")


def test_jeu_inconnu_refuse(tmp_path):
    with pytest.raises(ValueError, match="inconnu"):
        donnees_essai.installer_jeu("../../data", tmp_path)


def test_archive_modifiee_refusee(tmp_path, monkeypatch):
    copie = tmp_path / "jeux"
    shutil.copytree(donnees_essai.DOSSIER_JEUX, copie, ignore=shutil.ignore_patterns("tests", "__pycache__"))
    with open(copie / "api.tar.xz", "ab") as archive:
        archive.write(b"modification")
    monkeypatch.setattr(donnees_essai, "DOSSIER_JEUX", copie)
    monkeypatch.setattr(donnees_essai, "FICHIER_EMPREINTES", copie / "empreintes.sha256")
    with pytest.raises(ValueError, match="Empreinte différente"):
        donnees_essai.installer_jeu("api", tmp_path / "destination")
    assert not (tmp_path / "destination").exists()
