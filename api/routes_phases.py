"""Routes de lancement (clé « execution ») et de suivi (clé « lecture ») des phases."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response, status
from pydantic import StringConstraints

from . import schemas
from .executions import ExecutionEnCours
from .securite import Utilisateur, exiger_role

routeur = APIRouter(prefix="/api/v1", tags=["Phases"])
Executant = Annotated[Utilisateur, Depends(exiger_role("execution"))]
Lecteur = Annotated[Utilisateur, Depends(exiger_role("lecture"))]
IdentifiantExecution = Annotated[str, StringConstraints(pattern=r"^EXE-\d{8}-\d{6}-[0-9a-f]{4}$")]
REPONSES_LANCEMENT = {409: {"model": schemas.Probleme, "description": "Une exécution est déjà en cours"}}


def lancer(requete: Request, reponse: Response, utilisateur: Utilisateur, numeros_phases: list[int],
           parametres: dict) -> dict:
    """Lance l'exécution et répond 202 avec l'adresse de suivi (en-tête Location)."""
    adresse = requete.client.host if requete.client else None
    try:
        execution = requete.app.state.executions.lancer(numeros_phases, parametres, utilisateur.nom, adresse)
    except ExecutionEnCours:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Une exécution est déjà en cours. Réessaie quand elle est finie.")
    reponse.headers["Location"] = f"/api/v1/executions/{execution['identifiant']}"
    return execution


@routeur.post("/phases/0/executions", response_model=schemas.Execution, status_code=202, responses=REPONSES_LANCEMENT,
              summary="Lancer la phase 0 : construction des données (remplace data/brut)")
def lancer_phase0(requete: Request, reponse: Response, utilisateur: Executant, parametres: schemas.ParametresPhase0):
    return lancer(requete, reponse, utilisateur, [0], parametres.model_dump())


@routeur.post("/phases/1/executions", response_model=schemas.Execution, status_code=202, responses=REPONSES_LANCEMENT,
              summary="Lancer la phase 1 : extraction et contrôle (data/brut -> data/controle)")
def lancer_phase1(requete: Request, reponse: Response, utilisateur: Executant,
                  parametres: schemas.ParametresPhase1 | None = None):
    return lancer(requete, reponse, utilisateur, [1], (parametres or schemas.ParametresPhase1()).model_dump())


@routeur.post("/phases/2/executions", response_model=schemas.Execution, status_code=202, responses=REPONSES_LANCEMENT,
              summary="Lancer la phase 2 : transformation (data/controle -> data/entrepot)")
def lancer_phase2(requete: Request, reponse: Response, utilisateur: Executant):
    return lancer(requete, reponse, utilisateur, [2], {})


@routeur.post("/phases/3/executions", response_model=schemas.Execution, status_code=202, responses=REPONSES_LANCEMENT,
              summary="Lancer la phase 3 : chargement de la base (lectures indisponibles quelques secondes)")
def lancer_phase3(requete: Request, reponse: Response, utilisateur: Executant):
    return lancer(requete, reponse, utilisateur, [3], {})


@routeur.post("/chaine/executions", response_model=schemas.Execution, status_code=202, responses=REPONSES_LANCEMENT,
              summary="Lancer toute la chaîne : phases 0, 1, 2 et 3 à la suite")
def lancer_chaine(requete: Request, reponse: Response, utilisateur: Executant, parametres: schemas.ParametresChaine):
    return lancer(requete, reponse, utilisateur, [0, 1, 2, 3], parametres.model_dump())


@routeur.get("/executions", response_model=list[schemas.Execution], summary="Dernières exécutions")
def lister_executions(requete: Request, _utilisateur: Lecteur, nombre: Annotated[int, Query(ge=1, le=100)] = 20):
    return requete.app.state.executions.dernieres(nombre)


@routeur.get("/executions/{identifiant}", response_model=schemas.Execution, summary="Suivre une exécution")
def lire_execution(requete: Request, _utilisateur: Lecteur,
                   identifiant: Annotated[IdentifiantExecution, Path()]):
    execution = requete.app.state.executions.lire(identifiant)
    if execution is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"Exécution inconnue : {identifiant}.")
    return execution
