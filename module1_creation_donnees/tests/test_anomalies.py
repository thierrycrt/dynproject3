"""Injection d'anomalies : lignes ajoutées seulement, tout est noté, résultat reproductible."""
import ast
import hashlib
import shutil
from pathlib import Path

import pandas as pd
import pytest

from generateur.anomalies import injecter_anomalies, sans_accents

DOSSIER_MODULE = Path(__file__).resolve().parents[1]


def _nombre_de_lignes(dossier):
    return {chemin.relative_to(dossier).as_posix(): len(chemin.read_text(encoding="utf-8").splitlines())
            for chemin in dossier.rglob("*.csv") if "_verite_terrain" not in chemin.parts}


@pytest.fixture
def jeu_sale(jeu, tmp_path):
    dossier = tmp_path / "sale"
    shutil.copytree(jeu, dossier)
    journal = injecter_anomalies(dossier, multiplicateur=3.0, graine=11)
    return dossier, journal


def test_lignes_ajoutees_egales_aux_anomalies_notees(jeu, jeu_sale):
    dossier, journal = jeu_sale
    avant, apres = _nombre_de_lignes(jeu), _nombre_de_lignes(dossier)
    ajoutees = sum(apres.values()) - sum(avant.values())
    # Les corrections et les pièges modifient une ligne existante : ils n'en ajoutent pas.
    attendues = len(journal[~journal.famille.isin(["CORRECTION", "PIEGE_FAUX_POSITIF"])])
    assert ajoutees == attendues > 0


def test_toutes_les_familles_sont_presentes(jeu_sale):
    _, journal = jeu_sale
    assert set(journal.famille) == {"DOUBLON", "TECHNIQUE", "METIER", "REFERENCE", "CORRECTION", "PIEGE_FAUX_POSITIF"}
    assert {"DOUBLON_EXACT", "DOUBLON_IDENTIFIANT", "DOUBLON_IDENTIFIANT_METIER", "DOUBLON_TEXTE_NORMALISE",
            "RETOUR_CLIENT", "QUANTITE_NEGATIVE", "DATE_FUTURE", "PRODUIT_HORS_CATALOGUE"} <= set(journal.regle_attendue)
    # STOCK_NEGATIF est très rare (0,02 % des inventaires) : il n'apparaît pas toujours sur ce petit jeu.


def test_journal_ecrit_dans_la_verite_terrain(jeu_sale):
    dossier, journal = jeu_sale
    relu = pd.read_csv(dossier / "_verite_terrain" / "anomalies_injectees.csv", sep=";", dtype=str)
    assert len(relu) == len(journal)


def test_lignes_d_origine_conservees(jeu, jeu_sale):
    dossier, _ = jeu_sale
    fichier = sorted((jeu / "achats").glob("commandes_lignes_*.csv"))[0]
    lignes_origine = fichier.read_text(encoding="utf-8").splitlines()
    lignes_apres = (dossier / "achats" / fichier.name).read_text(encoding="utf-8").splitlines()
    position = 0
    for ligne in lignes_apres:                    # les lignes d'origine restent, dans le même ordre
        if position < len(lignes_origine) and ligne == lignes_origine[position]:
            position += 1
    assert position == len(lignes_origine)


def test_reproductible(jeu, tmp_path):
    empreintes = []
    for nom in ("premier", "second"):
        dossier = tmp_path / nom
        shutil.copytree(jeu, dossier)
        injecter_anomalies(dossier, graine=5)
        calcul = hashlib.sha256()
        for chemin in sorted(dossier.rglob("*.csv")):
            calcul.update(chemin.read_bytes())
        empreintes.append(calcul.hexdigest())
    assert empreintes[0] == empreintes[1]


def test_refuse_une_double_injection(jeu_sale):
    dossier, _ = jeu_sale
    with pytest.raises(ValueError):
        injecter_anomalies(dossier)


@pytest.mark.parametrize("multiplicateur", [0, -1, 50])
def test_refuse_un_multiplicateur_hors_bornes(jeu, tmp_path, multiplicateur):
    with pytest.raises(ValueError):
        injecter_anomalies(tmp_path, multiplicateur=multiplicateur)


def test_sans_accents():
    assert sans_accents("Crème Hygiène") == "Creme Hygiene"


def test_pas_de_variable_d_une_seule_lettre_dans_l_injecteur():
    """Règle du projet appliquée au nouveau code."""
    arbre = ast.parse((DOSSIER_MODULE / "generateur" / "anomalies.py").read_text(encoding="utf-8"))
    noms = {noeud.id for noeud in ast.walk(arbre) if isinstance(noeud, ast.Name) and isinstance(noeud.ctx, ast.Store)}
    noms |= {noeud.arg for noeud in ast.walk(arbre) if isinstance(noeud, ast.arg)}
    assert not {nom for nom in noms if len(nom) == 1 and nom != "_"}
