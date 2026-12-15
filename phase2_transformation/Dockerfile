# Image de la phase 2 : transformation (schéma en étoile et analyses).
# Elle se construit depuis la racine du dépôt (voir docker-compose.yml) :
# les phases 0 et 1 sont copiées aussi, car les tests s'en servent pour fabriquer un jeu d'essai.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY phase2_transformation/requirements.txt phase2_transformation/requirements.txt
RUN pip install --no-cache-dir -r phase2_transformation/requirements.txt

COPY phase0_construction_donnees phase0_construction_donnees
COPY phase1_extraction_controle phase1_extraction_controle
COPY phase2_transformation phase2_transformation

# On n'exécute pas le programme en administrateur.
RUN useradd --create-home --uid 1000 utilisateur && mkdir -p /app/data && chown utilisateur /app/data
USER utilisateur

WORKDIR /app/phase2_transformation
ENTRYPOINT ["python", "transformer.py"]
CMD ["--controle", "/app/data/controle", "--sortie", "/app/data/entrepot"]
