#!/usr/bin/env python3
"""Lance l'API sur l'ordinateur local.

Exemple (depuis la racine du dépôt) :
    export DYNPROJECT_API_CLES="thierry:execution:$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
    python -m api.lancer_api
Puis ouvrir http://127.0.0.1:8000/docs

Sans clé, pour travailler seul sur son ordinateur :
    python -m api.lancer_api --sans-cle

L'API n'écoute que l'ordinateur local (127.0.0.1) : elle n'est pas accessible depuis le réseau.
"""
from __future__ import annotations

import argparse
import sys

import uvicorn

from .application import creer_application
from .reglages import reglages_depuis_environnement

ADRESSE_LOCALE = "127.0.0.1"


def application_depuis_environnement():
    """Pour Docker : « uvicorn --factory api.lancer_api:application_depuis_environnement »."""
    return creer_application(reglages_depuis_environnement())


def main(arguments: list[str] | None = None) -> int:
    lecteur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    lecteur.add_argument("--port", type=int, default=8000, help="port (défaut 8000)")
    lecteur.add_argument("--sans-cle", action="store_true",
                         help="aucune clé demandée : seulement pour un usage local, seul sur son ordinateur")
    options = lecteur.parse_args(arguments)
    if not 1024 <= options.port <= 65535:
        raise SystemExit("Le port doit être entre 1024 et 65535.")
    if options.sans_cle:
        print("ATTENTION : API sans clé. Accessible seulement depuis cet ordinateur (127.0.0.1). "
              "Les actions sont notées au nom de « local ».")
    application = creer_application(reglages_depuis_environnement(sans_cle=options.sans_cle))
    uvicorn.run(application, host=ADRESSE_LOCALE, port=options.port, server_header=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
