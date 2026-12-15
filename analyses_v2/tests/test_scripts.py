"""Les scripts V2 tournent de bout en bout sur un jeu V3 et écrivent leurs fichiers dans le dossier de sortie."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

DOSSIER_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def lancer(script, *options):
    """Lance un script avec les mêmes variables d'environnement que les tests (dossiers temporaires)."""
    resultat = subprocess.run([sys.executable, str(DOSSIER_SCRIPTS / script), *options], env=os.environ.copy(),
                              capture_output=True, text=True, timeout=600)
    assert resultat.returncode == 0, resultat.stderr[-2000:]
    return resultat.stdout


@pytest.fixture(scope="module")
def sortie(donnees_v3):
    return Path(os.environ["DYNPROJECT_SORTIE_V2"])


def test_tout_sans_prevision(sortie):
    lancer("tout.py", "--pharmacie", "PH0001", "--sans-prevision")
    noms = {chemin.name for chemin in sortie.rglob("*") if chemin.is_file()}
    assert any(nom.startswith("ventes_hebdo_") and "_PH0001_" in nom for nom in noms)
    assert any(nom.startswith("ventes_TGs_PH0001_") for nom in noms)
    assert any(nom.startswith("fiche_TG01_PH0001_") for nom in noms)
    assert any(nom.startswith("risques_rupture_PH0001_") for nom in noms)
    assert any(nom.startswith("tuile_couverture_PH0001_") for nom in noms)


def test_prevision(sortie):
    texte = lancer("predic_ventes.py", "--pharmacie", "PH0002", "--semaines-test", "8", "--rapide")
    assert "Le modèle" in texte
    assert any(chemin.name.startswith("previsions_PH0002_") for chemin in (sortie / "prevision").iterdir())


def test_prevision_historique_trop_court(donnees_v3):
    resultat = subprocess.run([sys.executable, str(DOSSIER_SCRIPTS / "predic_ventes.py"), "--pharmacie", "PH0001",
                               "--semaines-test", "40"], env=os.environ.copy(), capture_output=True, text=True,
                              timeout=600)
    assert resultat.returncode != 0
    assert "Pas assez d'historique" in resultat.stderr


def test_code_pharmacie_refuse_par_les_scripts(donnees_v3):
    resultat = subprocess.run([sys.executable, str(DOSSIER_SCRIPTS / "moy_ventes_tgs.py"), "--pharmacie",
                               "PH0001;rm"], env=os.environ.copy(), capture_output=True, text=True, timeout=60)
    assert resultat.returncode == 2 and "Code pharmacie invalide" in resultat.stderr
