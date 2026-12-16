"""Jeux d'essai des tests : petits dossiers de données brutes déjà faits, rangés en archives .tar.xz.

La phase 0 (qui fabriquait ces jeux) a été retirée du projet. Les jeux ont été construits une fois
avec elle (dépôt, commit b6a1b21), puis compressés ici. Voir README.md de ce dossier.

Usage dans un conftest.py :
    sys.path.insert(0, str(DOSSIER_PROJET / "donnees_essai"))
    from donnees_essai import installer_jeu
    installer_jeu("phase2", dossier)          # décompresse donnees_essai/phase2.tar.xz dans dossier

Sécurité : empreinte SHA-256 vérifiée, seulement des fichiers et dossiers, rien hors du dossier de destination.
"""
from __future__ import annotations

import hashlib
import sys
import tarfile
from pathlib import Path

DOSSIER_JEUX = Path(__file__).resolve().parent
FICHIER_EMPREINTES = DOSSIER_JEUX / "empreintes.sha256"
JEUX = ("phase1_propre", "phase1_erreurs", "phase2", "phase3", "api", "api_petite_chaine")


def empreintes_attendues() -> dict[str, str]:
    """{nom de l'archive: empreinte}, lues dans empreintes.sha256."""
    lignes = FICHIER_EMPREINTES.read_text(encoding="utf-8").splitlines()
    return {ligne.split()[1]: ligne.split()[0] for ligne in lignes if ligne.strip()}


def installer_jeu(nom: str, destination: Path) -> Path:
    """Décompresse le jeu `nom` dans `destination` (créé s'il n'existe pas) et rend ce dossier."""
    if nom not in JEUX:
        raise ValueError(f"Jeu d'essai inconnu : {nom} (connus : {', '.join(JEUX)})")
    archive = DOSSIER_JEUX / f"{nom}.tar.xz"
    if hashlib.sha256(archive.read_bytes()).hexdigest() != empreintes_attendues()[archive.name]:
        raise ValueError(f"Empreinte différente pour {archive.name} : archive abîmée ou modifiée.")
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    racine = destination.resolve()
    with tarfile.open(archive, "r:xz") as archive_ouverte:
        membres = archive_ouverte.getmembers()
        for membre in membres:
            cible = (racine / membre.name).resolve()
            if not (membre.isfile() or membre.isdir()) or (cible != racine and racine not in cible.parents):
                raise ValueError(f"Élément refusé dans {archive.name} : {membre.name}")
        if sys.version_info >= (3, 12):
            archive_ouverte.extractall(destination, members=membres, filter="data")
        else:
            archive_ouverte.extractall(destination, members=membres)
    return destination
