# Image de la phase 3 : chargement en base et tableau de bord.
# Elle se construit depuis la racine du dépôt (voir docker-compose.yml) :
# les phases 0 à 2 sont copiées aussi, car les tests s'en servent pour fabriquer un jeu d'essai.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DYNPROJECT_BASE=/app/data/dynproject3.duckdb

WORKDIR /app

COPY phase3_chargement_affichage/requirements.txt phase3_chargement_affichage/requirements.txt
RUN pip install --no-cache-dir -r phase3_chargement_affichage/requirements.txt

COPY phase0_construction_donnees phase0_construction_donnees
COPY phase1_extraction_controle phase1_extraction_controle
COPY phase2_transformation phase2_transformation
COPY phase3_chargement_affichage phase3_chargement_affichage

# On n'exécute pas le programme en administrateur.
RUN useradd --create-home --uid 1000 utilisateur && mkdir -p /app/data && chown utilisateur /app/data
USER utilisateur

WORKDIR /app/phase3_chargement_affichage
# Par défaut : le tableau de bord. Dans le conteneur, il écoute sur toutes ses interfaces,
# mais docker-compose ne l'ouvre que sur l'ordinateur local (127.0.0.1).
EXPOSE 8501
CMD ["streamlit", "run", "tableau_de_bord.py", "--server.address", "0.0.0.0", "--server.port", "8501", \
     "--server.headless", "true", "--browser.gatherUsageStats", "false", "--client.toolbarMode", "viewer"]
