# Image de l'API. Elle se construit depuis la racine du dépôt (voir docker-compose.yml).
# Les phases 0 à 3 sont copiées : l'API réutilise leurs fonctions et leurs requêtes.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DYNPROJECT_DONNEES=/app/data

WORKDIR /app

COPY api/requirements.txt api/requirements.txt
RUN pip install --no-cache-dir -r api/requirements.txt

COPY phase0_construction_donnees phase0_construction_donnees
COPY phase1_extraction_controle phase1_extraction_controle
COPY phase2_transformation phase2_transformation
COPY phase3_chargement_affichage phase3_chargement_affichage
COPY api api

# On n'exécute pas le programme en administrateur.
RUN useradd --create-home --uid 1000 utilisateur && mkdir -p /app/data && chown utilisateur /app/data
USER utilisateur

# Dans le conteneur, l'API écoute sur toutes ses interfaces ;
# docker-compose ne l'ouvre que sur l'ordinateur local (127.0.0.1:8000).
EXPOSE 8000
CMD ["uvicorn", "--factory", "api.lancer_api:application_depuis_environnement", \
     "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]
