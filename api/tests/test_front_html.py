"""Tests du front HTML simple, servi par l'API sur /front/."""
from __future__ import annotations

import re

import pytest

from conftest import DOSSIER_API

DOSSIER_FRONT = DOSSIER_API.parent / "front_html"


def test_le_front_est_servi_sans_cle(client):
    reponse = client.get("/front/")
    assert reponse.status_code == 200
    assert "dynproject3" in reponse.text
    assert client.get("/front/js/application.js").status_code == 200


def test_la_racine_mene_au_front(client):
    reponse = client.get("/", follow_redirects=False)
    assert reponse.status_code == 307
    assert reponse.headers["location"] == "/front/"


def test_politique_de_securite_sur_le_front(client):
    entetes = client.get("/front/").headers
    assert "script-src 'self'" in entetes["content-security-policy"]
    assert "frame-ancestors 'none'" in entetes["content-security-policy"]
    assert entetes["x-frame-options"] == "DENY"


@pytest.mark.parametrize("adresse", ["/front/../api/reglages.py", "/front/%2e%2e/api/reglages.py",
                                     "/front/..%2fapi%2freglages.py", "/front/js/../../api/reglages.py"])
def test_impossible_de_sortir_du_dossier_du_front(client, adresse):
    reponse = client.get(adresse)
    assert reponse.status_code == 404 or "LONGUEUR_MINIMALE_CLE" not in reponse.text


def test_les_donnees_restent_protegees_par_la_cle(client):
    assert client.get("/api/v1/ventes/indicateurs").status_code == 401


def test_code_du_front_sans_html_brut_ni_script_dans_la_page():
    """Tout texte est posé avec textContent ; aucun script ni style écrit dans la page HTML."""
    interdits = [r"innerHTML", r"outerHTML", r"insertAdjacentHTML", r"document\.write", r"\beval\(",
                 r"new Function\(", r"localStorage\.setItem", r"setTimeout\(\s*['\"]"]
    for fichier in (DOSSIER_FRONT / "js").glob("*.js"):
        texte = fichier.read_text(encoding="utf-8")
        for motif in interdits:
            assert not re.search(motif, texte), f"{motif} trouvé dans {fichier.name}"
    page = (DOSSIER_FRONT / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"<script(?![^>]*\bsrc=)", page), "script écrit dans la page"
    assert "<style" not in page and " style=" not in page
    assert "Content-Security-Policy" in page


def test_la_cle_ne_va_que_vers_l_api():
    """Seul api.js appelle le réseau, et seulement l'adresse de l'API."""
    for fichier in (DOSSIER_FRONT / "js").glob("*.js"):
        texte = fichier.read_text(encoding="utf-8")
        if fichier.name != "api.js":
            assert "fetch(" not in texte and "XMLHttpRequest" not in texte, fichier.name
    api = (DOSSIER_FRONT / "js" / "api.js").read_text(encoding="utf-8")
    assert "sessionStorage" in api and "localStorage" not in api
    # Seules adresses citées : l'API locale, et l'adresse du front dans un commentaire.
    assert set(re.findall(r"https?://[\w.:]+", api)) <= {"http://127.0.0.1:8000", "http://localhost:4200"}
    assert "fetch(adresse" in api and "new URL(`${ADRESSE_API}" in api


def test_pages_v2_dans_le_menu_et_servies(client):
    """Chaque page reprise de la V2 est importée par application.js et servie par l'API."""
    application = (DOSSIER_FRONT / "js" / "application.js").read_text(encoding="utf-8")
    for fichier in sorted((DOSSIER_FRONT / "js").glob("page_v2_*.js")):
        assert f"./{fichier.name}" in application, fichier.name
        assert client.get(f"/front/js/{fichier.name}").status_code == 200
    for adresse in ("fiche-produit", "fiche-emplacement", "parc", "prevision", "risques-rupture", "tuile"):
        assert f"'{adresse}'" in application or f"{adresse}:" in application, adresse
