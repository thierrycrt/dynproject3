"""Tests de sécurité de l'API : clés, rôles, journal d'audit, CORS, base absente, code."""
from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient

from api.application import creer_application
from api.reglages import lire_cles
from conftest import CLE_EXECUTION, CLE_LECTURE, DOSSIER_API, creer_reglages

MOTS_INTERDITS = [
    r"\beval\(", r"\bexec\(", r"(?<![\w.])compile\(", r"__import__", r"\bpickle\b", r"\bsubprocess\b",
    r"os\.system", r"os\.popen", r"\bsocket\b", r"\burllib\b", r"\brequests\b", r"base64", r"FileResponse",
    r"0\.0\.0\.0",
]


# --- Clés et rôles ------------------------------------------------------------------
def test_sans_cle_refuse(client):
    reponse = client.get("/api/v1/pharmacies")
    assert reponse.status_code == 401
    assert reponse.headers["www-authenticate"] == "ApiKey"


def test_mauvaise_cle_refusee(client):
    assert client.get("/api/v1/pharmacies", headers={"X-API-Key": "pas-la-bonne-cle-123456"}).status_code == 401


def test_cle_de_lecture_ne_lit_pas_l_audit(client, lecture, execution):
    assert client.get("/api/v1/audit", headers=lecture).status_code == 403
    assert client.get("/api/v1/audit", headers=execution).status_code == 200


@pytest.mark.parametrize("texte", [
    "thierry:execution",                       # pas de clé
    "thierry:admin:" + "x" * 20,               # rôle inconnu
    "thierry:lecture:courte",                  # clé trop courte
    "thi erry:lecture:" + "x" * 20,            # nom invalide
    f"a:lecture:{'x' * 20},b:execution:{'x' * 20}",   # même clé pour deux noms
])
def test_cles_mal_declarees_refusees(texte):
    with pytest.raises(ValueError):
        lire_cles(texte)


# --- Journal d'audit ----------------------------------------------------------------
def test_refus_note_dans_l_audit_sans_la_cle(client, execution, dossier_donnees):
    client.get("/api/v1/qualite", headers={"X-API-Key": "tentative-cle-inconnue-42"})
    derniers = client.get("/api/v1/audit", params={"nombre": 5}, headers=execution).json()
    assert any(evenement["action"] == "ACCES_REFUSE" and evenement["parametres"]["route"] == "/api/v1/qualite"
               for evenement in derniers)
    contenu = (dossier_donnees / "api" / "journal_audit.jsonl").read_text(encoding="utf-8")
    for cle in (CLE_EXECUTION, CLE_LECTURE, "tentative-cle-inconnue-42"):
        assert cle not in contenu


# --- Navigateur : CORS et en-têtes --------------------------------------------------
def test_cors_seulement_pour_le_front_angular(client):
    autorise = client.options("/api/v1/pharmacies", headers={
        "Origin": "http://localhost:4200", "Access-Control-Request-Method": "GET"})
    assert autorise.headers.get("access-control-allow-origin") == "http://localhost:4200"
    refuse = client.options("/api/v1/pharmacies", headers={
        "Origin": "http://site-inconnu.example", "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in refuse.headers


def test_entetes_de_securite(client):
    reponse = client.get("/api/v1/sante")
    assert reponse.headers["x-content-type-options"] == "nosniff"
    assert reponse.headers["cache-control"] == "no-store"


# --- Base absente -------------------------------------------------------------------
def test_base_absente(tmp_path):
    client_sans_base = TestClient(creer_application(creer_reglages(tmp_path)))
    reponse = client_sans_base.get("/api/v1/pharmacies", headers={"X-API-Key": CLE_LECTURE})
    assert reponse.status_code == 503
    assert "phase 3" in reponse.json()["detail"]


# --- Code ---------------------------------------------------------------------------
def test_aucun_code_dangereux():
    for fichier in DOSSIER_API.rglob("*.py"):
        if "tests" in fichier.parts:
            continue
        texte = fichier.read_text(encoding="utf-8")
        for motif in MOTS_INTERDITS:
            assert not re.search(motif, texte), f"{motif} trouvé dans {fichier.name}"


def test_aucun_fichier_cache():
    caches = [chemin for chemin in DOSSIER_API.rglob(".*")
              if "__pycache__" not in chemin.parts and ".pytest_cache" not in chemin.parts]
    assert caches == []


def test_aucune_route_n_accepte_un_chemin_de_fichier(client):
    contrat = client.get("/openapi.json").json()
    for adresse, methodes in contrat["paths"].items():
        assert "path" not in adresse.lower() and "chemin" not in adresse.lower()
        for description in methodes.values():
            for parametre in description.get("parameters", []):
                assert not re.search(r"chemin|fichier|path|dossier", parametre["name"], re.IGNORECASE), adresse


def test_toutes_les_routes_protegees_sauf_sante(client):
    contrat = client.get("/openapi.json").json()
    for adresse, methodes in contrat["paths"].items():
        for description in methodes.values():
            protegee = bool(description.get("security"))
            assert protegee == (adresse != "/api/v1/sante"), adresse


def test_ecoute_seulement_l_ordinateur_local():
    texte = (DOSSIER_API / "lancer_api.py").read_text(encoding="utf-8")
    assert 'ADRESSE_LOCALE = "127.0.0.1"' in texte and "host=ADRESSE_LOCALE" in texte


def test_front_angular_sans_code_dangereux():
    """Le front n'insère jamais de HTML brut et ne garde pas la clé de façon durable."""
    dossier_front = DOSSIER_API.parent / "front_angular" / "src"
    interdits = [r"innerHTML", r"bypassSecurityTrust", r"localStorage\.setItem", r"\beval\(", r"new Function\("]
    for fichier in dossier_front.rglob("*.ts"):
        if fichier.name.endswith(".spec.ts"):
            continue
        texte = fichier.read_text(encoding="utf-8")
        for motif in interdits:
            assert not re.search(motif, texte), f"{motif} trouvé dans {fichier.name}"
