"""Écriture des fichiers CSV, confinée au dossier de sortie.

Format : UTF-8, séparateur « ; », décimale « , » (comme un export de logiciel d'officine).
Lecture avec pandas : pd.read_csv(fichier, sep=";", decimal=",")
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

SOUS_DOSSIERS_AUTORISES = ("referentiels", "ventes", "achats", "stock", "marketing", "_verite_terrain")
# Un nom de fichier : lettres minuscules, chiffres, « _ » et « - » seulement.
FORMAT_NOM_FICHIER = re.compile(r"^[a-z0-9_\-]{1,80}$")


class EcrivainCsv:
    """Écrit des tables dans dossier_sortie/sous_dossier/nom.csv, sans jamais sortir du dossier."""

    def __init__(self, dossier_sortie: Path) -> None:
        self.dossier_sortie = Path(dossier_sortie).resolve()
        self.fichiers_ecrits: dict[str, int] = {}   # chemin relatif -> nombre de lignes

    def chemin(self, sous_dossier: str, nom: str) -> Path:
        """Construit le chemin et refuse tout nom dangereux."""
        if sous_dossier not in SOUS_DOSSIERS_AUTORISES:
            raise ValueError(f"sous-dossier non autorisé : {sous_dossier!r}")
        if not FORMAT_NOM_FICHIER.match(nom):
            raise ValueError(f"nom de fichier non autorisé : {nom!r}")
        chemin = (self.dossier_sortie / sous_dossier / f"{nom}.csv").resolve()
        # Double vérification : le fichier doit rester dans le dossier de sortie.
        if self.dossier_sortie not in chemin.parents:
            raise ValueError("écriture hors du dossier de sortie refusée")
        return chemin

    def ecrire(self, sous_dossier: str, nom: str, table: pd.DataFrame) -> None:
        """Écrit la table. Si le fichier a déjà été écrit pendant cette exécution, on ajoute les lignes à la fin."""
        chemin = self.chemin(sous_dossier, nom)
        chemin.parent.mkdir(parents=True, exist_ok=True)
        cle = f"{sous_dossier}/{nom}.csv"
        deja_ecrit = cle in self.fichiers_ecrits
        table.to_csv(chemin, sep=";", decimal=",", index=False, encoding="utf-8",
                     mode="a" if deja_ecrit else "w", header=not deja_ecrit, date_format="%Y-%m-%d")
        self.fichiers_ecrits[cle] = self.fichiers_ecrits.get(cle, 0) + len(table)

    def ecrire_par_mois(self, sous_dossier: str, prefixe: str, table: pd.DataFrame, colonne_date: str) -> None:
        """Un fichier par mois : prefixe_AAAA-MM.csv."""
        if table.empty:
            return
        mois = pd.to_datetime(table[colonne_date]).dt.strftime("%Y-%m")
        for valeur_mois, morceau in table.groupby(mois, sort=True):
            self.ecrire(sous_dossier, f"{prefixe}_{valeur_mois}", morceau)
