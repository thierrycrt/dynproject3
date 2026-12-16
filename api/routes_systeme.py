"""Routes de santé, d'état des phases et de lecture du journal d'audit."""
from __future__ import annotations

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from . import schemas
from .securite import Utilisateur, exiger_role

VERSION_API = "1.0.0"
routeur = APIRouter(prefix="/api/v1", tags=["Système"])

# Phase -> (nom, fichier qui prouve que la phase a produit un résultat).
PREUVES_DES_PHASES = {
    0: ("Données brutes (data/brut)", ("brut", "manifeste.json")),
    1: ("Extraction et contrôle", ("controle", "manifeste.json")),
    2: ("Transformation", ("entrepot", "manifeste.json")),
    3: ("Chargement", None),     # la preuve est la base elle-même
}


@routeur.get("/sante", response_model=schemas.Sante, summary="L'API répond (sans clé)")
def sante(requete: Request):
    return {"statut": "ok", "version": VERSION_API, "cle_obligatoire": not requete.app.state.reglages.sans_cle}


@routeur.get("/etat", response_model=list[schemas.EtatPhase], summary="Résultats disponibles pour chaque phase")
def etat(requete: Request, _utilisateur: Annotated[Utilisateur, Depends(exiger_role("lecture"))]):
    reglages = requete.app.state.reglages
    phases = []
    for numero, (nom, preuve) in PREUVES_DES_PHASES.items():
        fichier = reglages.chemin_base if preuve is None else reglages.dossier(preuve[0]) / preuve[1]
        date_resultat = (dt.datetime.fromtimestamp(fichier.stat().st_mtime).astimezone()
                         if fichier.is_file() else None)
        phases.append({"phase": numero, "nom": nom, "disponible": fichier.is_file(), "date_resultat": date_resultat})
    return phases


@routeur.get("/audit", response_model=list[schemas.EvenementAudit],
             summary="Derniers événements du journal d'audit (clé d'exécution)")
def lire_audit(requete: Request, _utilisateur: Annotated[Utilisateur, Depends(exiger_role("execution"))],
               nombre: Annotated[int, Query(ge=1, le=1000)] = 100):
    return requete.app.state.journal_audit.derniers(nombre)
