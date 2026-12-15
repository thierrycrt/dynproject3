"""Création de l'application FastAPI : routes, erreurs, CORS, en-têtes de sécurité."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

# Les requêtes du tableau de bord (phase 3) sont réutilisées : mêmes chiffres partout.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "phase3_chargement_affichage"))

from . import routes_analyses_v2, routes_donnees, routes_phases, routes_systeme  # noqa: E402
from .audit import JournalAudit  # noqa: E402
from .executions import GestionnaireExecutions  # noqa: E402
from .reglages import Reglages  # noqa: E402
from .securite import ENTETE_CLE  # noqa: E402

journal_serveur = logging.getLogger("dynproject3.api")
# Le front HTML simple, servi par l'API sur /front/ (même adresse : pas besoin de CORS).
DOSSIER_FRONT = Path(__file__).resolve().parent.parent / "front_html"
# Politique de sécurité des pages du front : seulement ses propres fichiers et l'API.
POLITIQUE_FRONT = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                   "connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'")


TITRES_DES_ERREURS = {401: "Non authentifié", 403: "Accès refusé", 404: "Introuvable", 409: "Conflit",
                      422: "Paramètre invalide", 503: "Service indisponible"}


def probleme(statut: int, titre: str, detail: str, entetes: dict | None = None) -> JSONResponse:
    """Réponse d'erreur au format « problem+json »."""
    return JSONResponse(status_code=statut, media_type="application/problem+json", headers=entetes,
                        content={"type": "about:blank", "title": titre, "status": statut, "detail": detail})


def creer_application(reglages: Reglages, executeurs: dict | None = None) -> FastAPI:
    """executeurs : à remplacer seulement dans les tests (phases simulées)."""
    application = FastAPI(
        title="dynproject3 — API parapharmacie",
        version=routes_systeme.VERSION_API,
        description="Lancement et lecture des résultats des phases 0 à 3. Clé API dans l'en-tête X-API-Key.",
    )
    application.state.reglages = reglages
    application.state.journal_audit = JournalAudit(reglages.chemin_journal_audit)
    application.state.executions = GestionnaireExecutions(reglages, application.state.journal_audit, executeurs)

    # Le front HTML est servi par l'API elle-même (même adresse). Un front web servi ailleurs
    # (par exemple http://localhost:4200) doit être déclaré dans DYNPROJECT_API_ORIGINES.
    application.add_middleware(CORSMiddleware, allow_origins=list(reglages.origines_autorisees),
                               allow_methods=["GET", "POST"], allow_headers=[ENTETE_CLE, "Content-Type"])

    @application.middleware("http")
    async def entetes_de_securite(requete: Request, suite):
        reponse = await suite(requete)
        reponse.headers["X-Content-Type-Options"] = "nosniff"
        reponse.headers["Cache-Control"] = "no-store"
        if requete.url.path.startswith("/front"):
            reponse.headers["Content-Security-Policy"] = POLITIQUE_FRONT
            reponse.headers["X-Frame-Options"] = "DENY"
        return reponse

    @application.exception_handler(StarletteHTTPException)
    async def erreur_http(_requete: Request, erreur: StarletteHTTPException):
        titre = TITRES_DES_ERREURS.get(erreur.status_code, "Erreur")
        return probleme(erreur.status_code, titre, str(erreur.detail), getattr(erreur, "headers", None))

    @application.exception_handler(RequestValidationError)
    async def erreur_validation(_requete: Request, erreur: RequestValidationError):
        explications = []
        for detail in erreur.errors():
            champ = ".".join(str(morceau) for morceau in detail["loc"])
            # Nos propres règles (ValueError) ont un message en français : on le donne tel quel.
            if detail.get("type") == "value_error":
                explications.append(str(detail["msg"]).removeprefix("Value error, "))
            else:
                explications.append(f"valeur refusée pour {champ}")
        return probleme(422, "Paramètre invalide", "; ".join(explications) + ".")

    @application.exception_handler(Exception)
    async def erreur_inattendue(requete: Request, erreur: Exception):
        # Le détail reste dans le journal du serveur : rien d'interne n'est envoyé au client.
        journal_serveur.exception("Erreur sur %s", requete.url.path)
        return probleme(500, "Erreur interne", "Une erreur est survenue. Voir le journal du serveur.")

    application.include_router(routes_systeme.routeur)
    application.include_router(routes_donnees.routeur)
    application.include_router(routes_phases.routeur)
    application.include_router(routes_analyses_v2.routeur)

    if DOSSIER_FRONT.is_dir():
        # StaticFiles ne sert que les fichiers de ce dossier : impossible d'en sortir avec « ../ ».
        application.mount("/front", StaticFiles(directory=DOSSIER_FRONT, html=True), name="front")

        @application.get("/", include_in_schema=False)
        def accueil():
            return RedirectResponse("/front/")
    return application
