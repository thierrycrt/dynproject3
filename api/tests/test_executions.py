"""Tests de l'étape 2 : lancement et suivi des phases."""
from __future__ import annotations

import json
import threading
import time

import pytest
from fastapi.testclient import TestClient

from api.application import creer_application
from conftest import CLE_EXECUTION, CLE_LECTURE, creer_reglages
from donnees_essai import installer_jeu


def attendre_la_fin(client, identifiant: str, secondes_max: int = 120) -> dict:
    for _tentative in range(secondes_max * 10):
        execution = client.get(f"/api/v1/executions/{identifiant}", headers={"X-API-Key": CLE_LECTURE}).json()
        if execution["statut"] != "EN_COURS":
            return execution
        time.sleep(0.1)
    raise AssertionError("l'exécution ne s'est pas terminée à temps")


@pytest.fixture
def execution():
    return {"X-API-Key": CLE_EXECUTION}


# --- Vraie chaîne, sur un petit jeu -----------------------------------------------------
@pytest.fixture(scope="module")
def chaine_par_api(tmp_path_factory):
    """Lance les phases 1 à 3 par l'API, depuis un petit data/brut déjà fait (jeu d'essai « api_petite_chaine »)."""
    dossier = tmp_path_factory.mktemp("data_api")
    installer_jeu("api_petite_chaine", dossier / "brut")
    client = TestClient(creer_application(creer_reglages(dossier)))
    reponse = client.post("/api/v1/chaine/executions", json={"dateExtraction": "2026-01-15"},
                          headers={"X-API-Key": CLE_EXECUTION})
    assert reponse.status_code == 202, reponse.text
    return client, dossier, reponse, attendre_la_fin(client, reponse.json()["identifiant"])


def test_chaine_complete(chaine_par_api):
    client, _dossier, reponse, resultat = chaine_par_api
    assert reponse.headers["location"] == f"/api/v1/executions/{resultat['identifiant']}"
    assert resultat["statut"] == "TERMINEE", resultat["messageErreur"]
    assert set(resultat["resumes"]) == {"1", "2", "3"}
    assert resultat["resumes"]["1"]["lignesRejetees"] > 0
    assert resultat["parametres"]["dateExtraction"] == "2026-01-15"
    assert resultat["utilisateur"] == "thierry"
    # Les résultats sont aussitôt lisibles.
    etat = client.get("/api/v1/etat", headers={"X-API-Key": CLE_LECTURE}).json()
    assert all(phase["disponible"] for phase in etat)
    assert client.get("/api/v1/ventes/indicateurs", headers={"X-API-Key": CLE_LECTURE}).json()["nombreTickets"] > 0


def test_chaine_notee_dans_l_audit(chaine_par_api):
    _client, dossier, _reponse, resultat = chaine_par_api
    evenements = [json.loads(ligne) for ligne in
                  (dossier / "api" / "journal_audit.jsonl").read_text(encoding="utf-8").splitlines()]
    de_cette_execution = [(evenement["action"], evenement["resultat"]) for evenement in evenements
                          if evenement["identifiantExecution"] == resultat["identifiant"]]
    assert de_cette_execution == [("LANCER_CHAINE", "ACCEPTEE"), ("LANCER_CHAINE", "TERMINEE")]
    assert all(evenement["utilisateur"] == "thierry" for evenement in evenements)


def test_execution_enregistree_et_relue_apres_redemarrage(chaine_par_api):
    _client, dossier, _reponse, resultat = chaine_par_api
    fichier = dossier / "api" / "executions" / f"{resultat['identifiant']}.json"
    assert fichier.is_file()
    assert CLE_EXECUTION not in fichier.read_text(encoding="utf-8")
    nouveau_client = TestClient(creer_application(creer_reglages(dossier)))
    relue = nouveau_client.get(f"/api/v1/executions/{resultat['identifiant']}", headers={"X-API-Key": CLE_LECTURE})
    assert relue.json()["statut"] == "TERMINEE"


def test_phase1_sans_donnees_brutes(tmp_path, execution):
    client = TestClient(creer_application(creer_reglages(tmp_path)))
    reponse = client.post("/api/v1/phases/1/executions", headers=execution)
    resultat = attendre_la_fin(client, reponse.json()["identifiant"])
    assert resultat["statut"] == "ERREUR"
    assert "data/brut" in resultat["messageErreur"]
    assert str(tmp_path) not in resultat["messageErreur"]     # pas de chemin interne


# --- Règles, avec des phases simulées (rapides et contrôlables) ---------------------------
@pytest.fixture
def phases_simulees(tmp_path):
    """Chaque phase simulée attend le signal « liberer » avant de finir."""
    liberer = threading.Event()
    commencee = threading.Event()

    def phase_lente(_reglages, _parametres, afficher):
        commencee.set()
        afficher("phase simulée")
        liberer.wait(timeout=10)
        return {"simulee": True}

    executeurs = {numero: phase_lente for numero in range(4)}
    client = TestClient(creer_application(creer_reglages(tmp_path), executeurs=executeurs))
    return client, liberer, commencee


def test_une_seule_execution_a_la_fois(phases_simulees, execution):
    client, liberer, commencee = phases_simulees
    premiere = client.post("/api/v1/phases/2/executions", headers=execution)
    assert premiere.status_code == 202
    commencee.wait(timeout=5)
    deuxieme = client.post("/api/v1/phases/3/executions", headers=execution)
    assert deuxieme.status_code == 409
    liberer.set()
    assert attendre_la_fin(client, premiere.json()["identifiant"])["statut"] == "TERMINEE"
    # Une fois la première finie, on peut relancer.
    assert client.post("/api/v1/phases/2/executions", headers=execution).status_code == 202


def test_lectures_indisponibles_pendant_le_rechargement(phases_simulees, execution):
    client, liberer, commencee = phases_simulees
    lancement = client.post("/api/v1/phases/3/executions", headers=execution)
    commencee.wait(timeout=5)
    pendant = client.get("/api/v1/pharmacies", headers={"X-API-Key": CLE_LECTURE})
    assert pendant.status_code == 503 and pendant.headers["retry-after"] == "10"
    liberer.set()
    attendre_la_fin(client, lancement.json()["identifiant"])


def test_cle_de_lecture_ne_lance_rien(phases_simulees):
    client, _liberer, _commencee = phases_simulees
    reponse = client.post("/api/v1/phases/2/executions", headers={"X-API-Key": CLE_LECTURE})
    assert reponse.status_code == 403
    assert client.get("/api/v1/executions", headers={"X-API-Key": CLE_LECTURE}).json() == []


def test_plus_de_phase0_dans_l_api(phases_simulees, execution):
    """La phase 0 a été retirée : les données brutes sont déjà dans data/brut."""
    client, _liberer, _commencee = phases_simulees
    assert client.post("/api/v1/phases/0/executions", json={}, headers=execution).status_code in (404, 405)


def test_identifiant_d_execution_controle(phases_simulees):
    client, _liberer, _commencee = phases_simulees
    lecture = {"X-API-Key": CLE_LECTURE}
    assert client.get("/api/v1/executions/EXE-20990101-000000-abcd", headers=lecture).status_code == 404
    assert client.get("/api/v1/executions/..%2F..%2Fsecret", headers=lecture).status_code in (404, 422)
    assert client.get("/api/v1/executions/pas-un-identifiant", headers=lecture).status_code == 422
