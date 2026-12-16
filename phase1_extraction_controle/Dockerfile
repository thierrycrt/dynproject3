# Image de la phase 1 : extraction et contrôle.
# Elle se construit depuis la racine du dépôt (voir docker-compose.yml) :
# les jeux d'essai (donnees_essai) sont copiés aussi : les tests s'en servent.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY phase1_extraction_controle/requirements.txt phase1_extraction_controle/requirements.txt
RUN pip install --no-cache-dir -r phase1_extraction_controle/requirements.txt

COPY donnees_essai donnees_essai
COPY phase1_extraction_controle phase1_extraction_controle

# On n'exécute pas le programme en administrateur.
RUN useradd --create-home --uid 1000 utilisateur && mkdir -p /app/data && chown utilisateur /app/data
USER utilisateur

WORKDIR /app/phase1_extraction_controle
ENTRYPOINT ["python", "extraire_et_controler.py"]
CMD ["--source", "/app/data/brut", "--sortie", "/app/data/controle"]
