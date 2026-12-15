"""Réglages de l'API, lus dans les variables d'environnement.

Variables :
  DYNPROJECT_DONNEES      dossier des données (défaut : data/ à la racine du projet)
  DYNPROJECT_API_CLES     clés, séparées par des virgules, au format nom:role:cle
                          exemple : "thierry:execution:7f3c...,front:lecture:a91b..."
                          rôle « lecture » : lire les résultats ; rôle « execution » : lire et lancer les phases
  DYNPROJECT_API_ORIGINES sites autorisés à appeler l'API depuis un navigateur (défaut : http://localhost:4200)

Les clés ne sont jamais écrites dans le dépôt ni dans le journal.

Mode « sans clé » (option --sans-cle de lancer_api.py) : pour travailler seul sur son ordinateur.
L'API n'écoute alors que 127.0.0.1 ; chaque appel est noté au nom de « local ».
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

DOSSIER_PROJET = Path(__file__).resolve().parent.parent
ROLES = ("lecture", "execution")
LONGUEUR_MINIMALE_CLE = 16
FORMAT_NOM = re.compile(r"^[a-zA-Z0-9_\-]{1,40}$")


@dataclass(frozen=True)
class Cle:
    nom: str          # nom de la personne ou du programme, écrit dans le journal d'audit
    role: str         # « lecture » ou « execution »
    valeur: str       # la clé secrète


@dataclass(frozen=True)
class Reglages:
    dossier_donnees: Path
    cles: tuple[Cle, ...]
    origines_autorisees: tuple[str, ...] = ("http://localhost:4200",)
    lignes_max_par_page: int = 500
    sans_cle: bool = False      # True : aucune clé demandée (usage local uniquement)
    noms_dossiers: dict = field(default_factory=lambda: {
        "brut": "brut", "controle": "controle", "entrepot": "entrepot", "api": "api"})

    @property
    def chemin_base(self) -> Path:
        return self.dossier_donnees / "dynproject3.duckdb"

    def dossier(self, nom: str) -> Path:
        """Un des dossiers fixes du projet. Aucun chemin ne vient de l'extérieur."""
        return self.dossier_donnees / self.noms_dossiers[nom]

    @property
    def chemin_journal_audit(self) -> Path:
        return self.dossier("api") / "journal_audit.jsonl"


def lire_cles(texte: str) -> tuple[Cle, ...]:
    """« nom:role:cle,nom:role:cle » -> liste de clés vérifiées."""
    cles = []
    for morceau in filter(None, (partie.strip() for partie in texte.split(","))):
        elements = morceau.split(":")
        if len(elements) != 3:
            raise ValueError("format de clé attendu : nom:role:cle")
        nom, role, valeur = elements
        if not FORMAT_NOM.match(nom):
            raise ValueError(f"nom de clé invalide : {nom!r}")
        if role not in ROLES:
            raise ValueError(f"rôle inconnu pour {nom} : {role!r} (lecture ou execution)")
        if len(valeur) < LONGUEUR_MINIMALE_CLE:
            raise ValueError(f"clé trop courte pour {nom} : au moins {LONGUEUR_MINIMALE_CLE} caractères")
        cles.append(Cle(nom, role, valeur))
    if len({cle.valeur for cle in cles}) != len(cles):
        raise ValueError("deux noms ont la même clé")
    return tuple(cles)


def reglages_depuis_environnement(sans_cle: bool = False) -> Reglages:
    dossier = Path(os.environ.get("DYNPROJECT_DONNEES", DOSSIER_PROJET / "data")).resolve()
    cles = lire_cles(os.environ.get("DYNPROJECT_API_CLES", ""))
    if not cles and not sans_cle:
        raise SystemExit("Aucune clé : définis DYNPROJECT_API_CLES (voir api/README.md), "
                         "ou lance l'API en local avec --sans-cle.")
    origines = tuple(filter(None, (origine.strip() for origine in
                                   os.environ.get("DYNPROJECT_API_ORIGINES", "http://localhost:4200").split(","))))
    return Reglages(dossier_donnees=dossier, cles=cles, origines_autorisees=origines, sans_cle=sans_cle)
