"""Tests de la tuile « Couverture produits à risque » (reprise de la V2)."""
from __future__ import annotations

import duckdb
import pytest
from streamlit.testing.v1 import AppTest

from affichage import tuile
from affichage.graphiques import COULEURS_RISQUE
from conftest import DOSSIER_PHASE3
from pages_html import calculs


@pytest.fixture(scope="module")
def risques(chaine) -> dict:
    # Même réglage que la connexion du tableau de bord (DuckDB refuse deux réglages différents sur un même fichier).
    with duckdb.connect(str(chaine["base"]), read_only=True) as connexion:
        return calculs.risques_rupture_de_la_pharmacie(connexion, calculs.pharmacie_par_defaut(connexion))


@pytest.mark.parametrize("horizon", calculs.HORIZONS_RUPTURE)
def test_lignes_de_la_tuile(risques, horizon):
    donnees = tuile.donnees_tuile_rupture(risques, horizon, 5)
    assert len(donnees["lignes"]) == min(5, len(risques["produits"]))
    # Même sélection que la règle de la V2 : le plus risqué d'abord.
    attendus = calculs.selection_tuile(risques["produits"], horizon, 5)
    assert [ligne["detail"].split(" · ")[0] for ligne in donnees["lignes"]] == [produit["code_produit"] for produit in attendus]
    for ligne, produit in zip(donnees["lignes"], attendus):
        assert ligne["couleur"] == COULEURS_RISQUE[produit[f"risque_{horizon}j"]]
        assert ligne["detail"].endswith(f"{int(produit[f'proba_rupture_{horizon}j'] * 100)} %")
    compteurs = risques["compteurs"]
    assert f"{compteurs[f'rupture_probable_{horizon}j']} probable(s)" in donnees["sous_titre"]
    # Les produits déjà en rupture ne sont ni comptés ni affichés.
    assert "déjà en rupture" not in donnees["sous_titre"]
    assert all(produit["stock_actuel"] > 0 for produit in risques["produits"])


def test_html_de_la_tuile(risques):
    html = tuile.html_tuile(tuile.donnees_tuile_rupture(risques, 15, 5))
    assert "Couverture produits à risque" in html and html.count('class="tuile-ligne"') == 5
    assert "<script" not in html and "<html" not in html


def test_libelle_piege_reste_du_texte():
    donnees = {"titre": "Tuile", "lignes": [{"libelle": "<script>alert(1)</script>", "valeur": "3",
                                             "couleur": "#d9534f", "infobulle": '" onmouseover="alert(1)'}]}
    html = tuile.html_tuile(donnees)
    assert "<script>alert" not in html and "&lt;script&gt;" in html
    assert 'onmouseover="alert' not in html


def test_couleur_inattendue_refusee():
    with pytest.raises(ValueError):
        tuile.html_tuile({"titre": "Tuile", "lignes": [{"libelle": "A", "valeur": "1",
                                                        "couleur": "red;background:url(x)"}]})


def test_tuile_dans_le_tableau_de_bord(chaine, monkeypatch):
    monkeypatch.setenv("DYNPROJECT_BASE", str(chaine["base"]))
    application = AppTest.from_file(str(DOSSIER_PHASE3 / "tableau_de_bord.py"), default_timeout=120)
    application.run()
    assert not application.exception
    textes_html = [element.proto.body for element in application.get("html")]
    assert any("Couverture produits à risque" in texte for texte in textes_html)
    application.selectbox(key="rupture_tuile").set_value(8).run()
    texte = next(element.proto.body for element in application.get("html") if "tuile-ligne" in element.proto.body)
    assert texte.count('class="tuile-ligne"') == 8
