# Image de la phase 0 : construction des données.
FROM python:3.12-slim

# Pas de fichiers .pyc, affichage immédiat des messages.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app/phase0_construction_donnees

# Les dépendances d'abord : Docker les garde en cache si elles ne changent pas.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# On n'exécute pas le programme en administrateur.
RUN useradd --create-home --uid 1000 utilisateur && mkdir -p /app/data && chown utilisateur /app/data
USER utilisateur

ENTRYPOINT ["python", "construire_donnees.py"]
CMD ["--sortie", "/app/data/brut"]
