"""Tests du tableau de bord, sans navigateur (outil de test de Streamlit)."""
from __future__ import annotations

import pytest
from streamlit.testing.v1 import AppTest

from conftest import DOSSIER_PHASE3

FICHIER_TABLEAU = str(DOSSIER_PHASE3 / "tableau_de_bord.py")


@pytest.fixture
def application(chaine, monkeypatch):
    monkeypatch.setenv("DYNPROJECT_BASE", str(chaine["base"]))
    application_test = AppTest.from_file(FICHIER_TABLEAU, default_timeout=60)
    application_test.run()
    return application_test


def test_tous_les_onglets_s_affichent_sans_erreur(application):
    assert not application.exception
    assert [onglet.label for onglet in application.tabs] == [
        "Vue d'ensemble", "Produits", "Têtes de gondole", "Achats et stock", "Qualité des données"]
    libelles = [indicateur.label for indicateur in application.metric]
    assert "Chiffre d'affaires TTC" in libelles and "Tête de gondole" in libelles and "Lignes lues" in libelles


def test_filtre_une_pharmacie(application):
    chiffre_avant = application.metric[0].value
    application.sidebar.multiselect[0].select("PH0001").run()
    assert not application.exception
    assert application.metric[0].value != chiffre_avant


def test_pharmacie_test_cachee_par_defaut(application):
    assert "PH0000" not in application.sidebar.multiselect[0].options[0]
    application.sidebar.checkbox[0].check().run()
    assert any("PH0000" in option for option in application.sidebar.multiselect[0].options)


def test_base_absente(tmp_path, monkeypatch):
    monkeypatch.setenv("DYNPROJECT_BASE", str(tmp_path / "absente.duckdb"))
    application_test = AppTest.from_file(FICHIER_TABLEAU, default_timeout=30)
    application_test.run()
    assert "Base introuvable" in application_test.error[0].value
