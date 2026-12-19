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


ONGLETS = ["Vue d'ensemble", "Produits", "Moyenne des ventes produit", "Têtes de gondole", "Ventes TG",
           "Ventes TG globales", "Achats et stock", "Risque de rupture", "Prévision des ventes", "Qualité des données"]


def test_tous_les_onglets_s_affichent_sans_erreur(application):
    assert not application.exception
    assert [onglet.label for onglet in application.tabs] == ONGLETS
    libelles = [indicateur.label for indicateur in application.metric]
    assert "Chiffre d'affaires TTC" in libelles and "Tête de gondole" in libelles and "Lignes lues" in libelles
    # Onglets repris de la V2 : moyenne produit, ventes TG, TG globales, risque de rupture.
    for libelle in ("Écart vs référence", "Occupation", "CA additionnel", "Rupture probable à 15 jours"):
        assert libelle in libelles
    assert "Déjà en rupture" not in libelles      # les produits déjà en rupture ne sont pas affichés
    # Le petit jeu (1 an) n'a pas de prévision : l'onglet le dit, sans erreur.
    assert any("86 semaines" in message.value for message in application.info)


def test_analyses_sur_deux_ans(chemin_base_deux_ans, monkeypatch):
    """Sur 2 ans, l'onglet prévision affiche les 4 semaines prévues et la qualité du modèle."""
    monkeypatch.setenv("DYNPROJECT_BASE", str(chemin_base_deux_ans))
    application_test = AppTest.from_file(FICHIER_TABLEAU, default_timeout=120)
    application_test.run()
    assert not application_test.exception
    libelles = [indicateur.label for indicateur in application_test.metric]
    assert sum(libelle.startswith("S+") for libelle in libelles) == 4
    assert "Erreur du modèle (WAPE)" in libelles
    assert not any("86 semaines" in message.value for message in application_test.info)


def test_choix_d_un_autre_produit_et_d_un_autre_emplacement(application):
    """Changer de produit ou d'emplacement recalcule l'onglet sans erreur."""
    application.selectbox(key="produit_code").select_index(1).run()
    application.selectbox(key="tg_code").select_index(1).run()
    application.radio(key="rupture_horizon").set_value(60).run()
    application.radio(key="parc_periode").set_value("3 derniers mois").run()
    assert not application.exception


def test_base_absente(tmp_path, monkeypatch):
    monkeypatch.setenv("DYNPROJECT_BASE", str(tmp_path / "absente.duckdb"))
    application_test = AppTest.from_file(FICHIER_TABLEAU, default_timeout=30)
    application_test.run()
    assert "Base introuvable" in application_test.error[0].value
