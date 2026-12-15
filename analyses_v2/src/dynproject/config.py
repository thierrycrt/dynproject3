"""Paramètres centraux du projet : chemins, format des fichiers, règles métier.

Tout ce qui peut changer d'un usage à l'autre est ici et nulle part ailleurs.
Les autres modules importent ces valeurs (from . import config).
"""
import os
from pathlib import Path

# ---------- Chemins ----------
# Ce fichier est dans analyses_v2/src/dynproject/ : parents[3] = racine du dépôt V3.
# Les chemins sont calculés à partir de l'emplacement du fichier, pas du dossier où l'on lance
# la commande : les scripts marchent depuis n'importe quel dossier.
# Adaptation V3 : les données viennent des phases 1 et 2 de la V3 (data/controle et data/entrepot).
# Les variables d'environnement DYNPROJECT_CONTROLE, DYNPROJECT_ENTREPOT et DYNPROJECT_SORTIE_V2
# permettent de lire ou d'écrire ailleurs (tests, Docker).
RACINE = Path(__file__).resolve().parents[3]
DOSSIER_CONTROLE = Path(os.environ.get("DYNPROJECT_CONTROLE", RACINE / "data" / "controle"))   # phase 1 V3
DOSSIER_ENTREPOT = Path(os.environ.get("DYNPROJECT_ENTREPOT", RACINE / "data" / "entrepot"))   # phase 2 V3
DOSSIER_OUT = Path(os.environ.get("DYNPROJECT_SORTIE_V2", RACINE / "data" / "analyses_v2"))    # pages et CSV

# Suivi des exécutions (suivi.py) : runs et artefacts MLflow dans le dossier mlruns/ des sorties.
# Stockage « fichiers » plutôt que SQLite : MLflow 3.1 ne fonctionne pas en SQLite avec SQLAlchemy >= 2.1.
# La variable d'environnement MLFLOW_TRACKING_URI, si elle est posée, remplace MLFLOW_URI.
DOSSIER_MLFLOW = DOSSIER_OUT / "mlruns"
MLFLOW_URI = DOSSIER_MLFLOW.resolve().as_uri()

# ---------- Pharmacies ----------
# Chaque analyse porte sur UNE pharmacie (option --pharmacie des scripts).
# Adaptation V3 : la liste des pharmacies est lue dans l'entrepôt (PH0000 à PH0020 par défaut).
# PH0000 est la pharmacie test (chiffres réguliers, sert à contrôler les scripts) : à exclure des présentations.
PHARMACIE_DEFAUT = "PH0001"

# ---------- Format des CSV (format français) ----------
CSV_SEP = ";"
CSV_DECIMAL = ","

# ---------- Règles métier ----------
SEMAINES_PAR_AN = 52              # 52 semaines = même jour de la semaine, un an avant
SEMAINES_AVANT_REFERENCE = 4      # semaines avant une diffusion qui servent à recaler la référence
SEMAINES_APRES_DIFFUSION = 4      # semaines colorées « après diffusion » dans la fiche produit

# Hypothèse : aucun coût d'écran dans les données. Coût d'une semaine de diffusion d'UN produit
# sur UN emplacement, en euros. Sert uniquement à la rentabilité = CA additionnel / coût.
COUT_SEMAINE_DIFFUSION = 100.0

# ---------- Risque de rupture (rupture.py) ----------
HORIZONS_RUPTURE = (15, 30, 60)   # jours
SEUIL_RUPTURE_PROBABLE = 0.50     # proba >= 50 % -> « probable »
SEUIL_RUPTURE_SURVEILLER = 0.20   # proba >= 20 % -> « à surveiller »
# Bornes de l'option --simulations : au-delà, les tableaux de la simulation (simulations x jours)
# ne tiennent plus en mémoire et le script ferait tomber la machine.
SIMULATIONS_MIN = 100
SIMULATIONS_MAX = 20_000
