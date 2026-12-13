"""Chaîne du module 2 : extraction (copie brute) puis contrôle (quarantaine) dans une base DuckDB.

  charger() : lit les CSV, garde une copie brute, contrôle, remplit les tables et la quarantaine.
  rejouer() : refait uniquement les contrôles à partir de la copie brute d'une base existante
              (utile après avoir modifié une règle). Les CSV ne sont pas relus.

La base est construite dans un fichier temporaire puis renommée :
une base existante n'est jamais laissée à moitié écrite.
"""
from __future__ import annotations

import datetime as dt
import os
from pathlib import Path

import duckdb

from .brut import ErreurExtraction, copier_fichiers, creer_tables_brutes, nom_table_brute
from .regles import TABLES
from .traitement import Controleur

DOSSIER_ICI = Path(__file__).resolve().parent


class ErreurIngestion(Exception):
    pass


def verifier_chemins(dossier_donnees: Path | None, base: Path) -> tuple[Path | None, Path]:
    base = Path(base).resolve()
    if base.suffix != ".duckdb":
        raise ErreurIngestion("la base doit avoir l'extension .duckdb")
    if base.is_symlink() or base.is_dir():
        raise ErreurIngestion(f"{base} est un lien ou un dossier : refusé")
    if dossier_donnees is None:
        return None, base
    dossier_donnees = Path(dossier_donnees).resolve()
    if not (dossier_donnees / "referentiels").is_dir():
        raise ErreurIngestion(f"{dossier_donnees} n'est pas un jeu de données du module 1 (dossier referentiels absent)")
    if dossier_donnees == base.parent or dossier_donnees in base.parent.parents:
        raise ErreurIngestion("la base ne doit pas être écrite à l'intérieur du dossier de données raw")
    return dossier_donnees, base


def _fichier_temporaire(base: Path) -> Path:
    temporaire = base.with_name(base.name + ".construction")
    for fichier in (temporaire, Path(str(temporaire) + ".wal")):
        if fichier.is_file():
            fichier.unlink()
    return temporaire


def _creer_structure(connexion: duckdb.DuckDBPyConnection) -> None:
    connexion.execute((DOSSIER_ICI / "schema.sql").read_text(encoding="utf-8"))


def _finaliser(connexion: duckdb.DuckDBPyConnection, source: str, journal) -> dict[str, int]:
    """Vues, traçabilité, puis écriture sur disque."""
    connexion.execute((DOSSIER_ICI / "vues.sql").read_text(encoding="utf-8"))
    connexion.execute((DOSSIER_ICI / "vues_qualite.sql").read_text(encoding="utf-8"))
    compteurs = {configuration.table: connexion.execute(f"SELECT count(*) FROM {configuration.table}").fetchall()[0][0]
                 for configuration in TABLES}
    connexion.execute("CREATE TABLE _chargement (charge_le TIMESTAMP, source VARCHAR, nom_table VARCHAR, nb_lignes BIGINT)")
    maintenant = dt.datetime.now().replace(microsecond=0)
    connexion.executemany("INSERT INTO _chargement VALUES (?, ?, ?, ?)",
                          [(maintenant, source, table, nombre) for table, nombre in compteurs.items()])
    connexion.execute("CHECKPOINT")
    resume = connexion.execute("SELECT phrase FROM v_qualite_resume").fetchall()[0][0]
    journal(f"\n  {resume}")
    return compteurs


def _construire(base: Path, preparation, date_extraction: dt.date, source: str, journal) -> dict[str, int]:
    """Construit la base dans un fichier temporaire, puis la met en place si tout s'est bien passé."""
    temporaire = _fichier_temporaire(base)
    connexion = duckdb.connect(str(temporaire))
    connexion.execute("SET enable_progress_bar = false")
    try:
        _creer_structure(connexion)
        preparation(connexion)
        Controleur(connexion, date_extraction, journal).tout_controler(TABLES)
        compteurs = _finaliser(connexion, source, journal)
    except Exception:
        connexion.close()
        temporaire.unlink(missing_ok=True)
        raise
    connexion.close()
    os.replace(temporaire, base)
    return compteurs


def charger(dossier_donnees: Path, base: Path, force: bool = False, date_extraction: dt.date | None = None,
            journal=print) -> dict[str, int]:
    """Extraction des CSV + contrôle. Renvoie le nombre de lignes acceptées par table."""
    dossier_donnees, base = verifier_chemins(dossier_donnees, base)
    if base.exists() and not force:
        raise ErreurIngestion(f"{base} existe déjà (utilise --force pour la reconstruire)")
    base.parent.mkdir(parents=True, exist_ok=True)

    def preparation(connexion):
        creer_tables_brutes(connexion, TABLES)
        try:
            copier_fichiers(connexion, dossier_donnees, TABLES, journal)
        except ErreurExtraction as erreur:
            raise ErreurIngestion(str(erreur)) from erreur

    return _construire(base, preparation, date_extraction or dt.date.today(), str(dossier_donnees), journal)


def rejouer(base: Path, date_extraction: dt.date | None = None, journal=print) -> dict[str, int]:
    """Refait tous les contrôles à partir de la copie brute de la base, sans relire les CSV."""
    _, base = verifier_chemins(None, base)
    if not base.is_file():
        raise ErreurIngestion(f"{base} introuvable")

    def preparation(connexion):
        connexion.execute("ATTACH ? AS ancienne (READ_ONLY)", [str(base)])
        connexion.execute("CREATE SCHEMA brut")
        tables_brutes = connexion.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_catalog = 'ancienne' AND table_schema = 'brut'"
        ).fetchall()
        attendues = {nom_table_brute(configuration.table).split(".")[1] for configuration in TABLES} | {"lignes_illisibles"}
        for (nom,) in tables_brutes:
            if nom not in attendues:
                raise ErreurIngestion(f"table brute inattendue : {nom}")
            connexion.execute(f"CREATE TABLE brut.{nom} AS SELECT * FROM ancienne.brut.{nom}")
        connexion.execute("INSERT INTO sources SELECT * FROM ancienne.main.sources")
        connexion.execute("DETACH ancienne")
        journal("  copie brute reprise de la base existante (CSV non relus)")

    return _construire(base, preparation, date_extraction or dt.date.today(), f"rejeu de {base.name}", journal)
