"""Étape 1 : copie brute des fichiers, sans aucune modification.

Chaque CSV est copié dans le schéma « brut » de la base :
  * toutes les colonnes en texte (VARCHAR), valeurs vides comprises, exactement comme dans le fichier ;
  * avec le nom du fichier et le numéro de ligne d'origine ;
  * une ligne illisible (mauvais nombre de colonnes) est gardée dans brut.lignes_illisibles.
L'empreinte SHA-256 de chaque fichier est enregistrée dans la table « sources ».
Ces tables ne sont plus jamais modifiées : on peut toujours rejouer les contrôles à partir d'elles.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
from pathlib import Path

import duckdb
import pandas as pd

from .regles import ConfigurationTable


class ErreurExtraction(Exception):
    pass


def nom_table_brute(table: str) -> str:
    """« verite.uplift_diffusions » devient « brut.verite_uplift_diffusions »."""
    return "brut." + table.replace(".", "_")


def colonnes_attendues(connexion: duckdb.DuckDBPyConnection, table: str) -> list[str]:
    schema, nom = table.split(".") if "." in table else ("main", table)
    lignes = connexion.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_schema = ? AND table_name = ? "
        "ORDER BY ordinal_position", [schema, nom]).fetchall()
    return [colonne for (colonne,) in lignes]


def empreinte_sha256(chemin: Path) -> str:
    calcul = hashlib.sha256()
    with open(chemin, "rb") as fichier:
        for bloc in iter(lambda: fichier.read(1 << 20), b""):
            calcul.update(bloc)
    return calcul.hexdigest()


def creer_tables_brutes(connexion: duckdb.DuckDBPyConnection, configurations: list[ConfigurationTable]) -> None:
    connexion.execute("CREATE SCHEMA brut")
    for configuration in configurations:
        colonnes = colonnes_attendues(connexion, configuration.table)
        definition = ", ".join(f'"{colonne}" VARCHAR' for colonne in colonnes)
        connexion.execute(f"CREATE TABLE {nom_table_brute(configuration.table)} "
                          f"({definition}, _fichier VARCHAR NOT NULL, _ligne INTEGER NOT NULL)")
    connexion.execute("""CREATE TABLE brut.lignes_illisibles (
        table_source VARCHAR, _fichier VARCHAR, _ligne INTEGER, contenu_brut VARCHAR, nb_colonnes INTEGER)""")


def copier_fichiers(connexion: duckdb.DuckDBPyConnection, dossier_donnees: Path,
                    configurations: list[ConfigurationTable], journal=print) -> None:
    """Copie tous les CSV dans le schéma brut et enregistre leurs empreintes."""
    extrait_le = dt.datetime.now().replace(microsecond=0)
    for configuration in configurations:
        fichiers = sorted((dossier_donnees / configuration.dossier).glob(configuration.motif_fichier))
        if not fichiers:
            if configuration.facultatif:
                continue
            raise ErreurExtraction(f"aucun fichier {configuration.dossier}/{configuration.motif_fichier}")
        colonnes = colonnes_attendues(connexion, configuration.table)
        total_lignes = 0
        for chemin in fichiers:
            nom_relatif = f"{configuration.dossier}/{chemin.name}"
            lignes_lues, illisibles = _lire_csv(chemin, colonnes, nom_relatif)
            if lignes_lues:
                tableau = pd.DataFrame([valeurs for _, valeurs in lignes_lues], columns=colonnes, dtype=object)
                tableau["_fichier"] = nom_relatif
                tableau["_ligne"] = [numero for numero, _ in lignes_lues]
                connexion.register("tableau_a_copier", tableau)
                connexion.execute(f"INSERT INTO {nom_table_brute(configuration.table)} SELECT * FROM tableau_a_copier")
                connexion.unregister("tableau_a_copier")
            if illisibles:
                connexion.executemany("INSERT INTO brut.lignes_illisibles VALUES (?, ?, ?, ?, ?)",
                                      [(configuration.table, nom_relatif, numero, contenu, nombre)
                                       for numero, contenu, nombre in illisibles])
            nb_lignes = len(lignes_lues) + len(illisibles)
            total_lignes += nb_lignes
            connexion.execute("INSERT INTO sources VALUES (?, ?, ?, ?, ?, ?)",
                              [nom_relatif, configuration.table, nb_lignes, chemin.stat().st_size,
                               empreinte_sha256(chemin), extrait_le])
        journal(f"  copie brute  {configuration.table:<34} {total_lignes:>10,} lignes".replace(",", " "))


def _lire_csv(chemin: Path, colonnes: list[str], nom_relatif: str):
    """Lit un CSV ligne à ligne. Renvoie les lignes lisibles et les lignes illisibles, avec leur numéro."""
    lignes_lues, illisibles = [], []
    with open(chemin, encoding="utf-8", newline="") as fichier:
        lecteur = csv.reader(fichier, delimiter=";", quotechar='"')
        entete = next(lecteur, None)
        if entete != colonnes:
            raise ErreurExtraction(f"{nom_relatif} : colonnes {entete} au lieu de {colonnes}")
        for valeurs in lecteur:
            numero = lecteur.line_num
            if not valeurs:
                continue                      # ligne vide en fin de fichier
            if len(valeurs) != len(colonnes):
                illisibles.append((numero, ";".join(valeurs), len(valeurs)))
            else:
                lignes_lues.append((numero, valeurs))
    return lignes_lues, illisibles
