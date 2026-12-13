"""Chargement des CSV raw du module 1 dans une base DuckDB.

Principes :
  * le schéma (schema.sql) est créé avant tout chargement : clés primaires, clés étrangères et CHECK
    rejettent immédiatement une donnée incohérente ;
  * l'en-tête de chaque CSV doit correspondre exactement aux colonnes de la table ;
  * le nombre de lignes chargées est comparé au nombre de lignes des CSV ;
  * la base est construite dans un fichier temporaire puis renommée : une base existante n'est jamais
    laissée à moitié écrite ;
  * les chemins sont passés à DuckDB en paramètres (jamais concaténés dans le SQL).
"""
from __future__ import annotations

import datetime as dt
import os
from pathlib import Path

import duckdb

ICI = Path(__file__).resolve().parent

# (table, dossier, motif de fichier) dans l'ordre imposé par les clés étrangères
TABLES = [
    ("fournisseurs", "referentiels", "fournisseurs.csv"),
    ("pharmacies", "referentiels", "pharmacies.csv"),
    ("produits", "referentiels", "produits.csv"),
    ("assortiment", "referentiels", "assortiment.csv"),
    ("tarifs_vente", "referentiels", "tarifs_vente.csv"),
    ("emplacements", "referentiels", "emplacements.csv"),
    ("conditions_commerciales", "achats", "conditions_commerciales.csv"),
    ("ruptures_fournisseurs", "fournisseurs", "ruptures_fournisseurs.csv"),
    ("campagnes", "marketing", "campagnes.csv"),
    ("diffusions", "marketing", "diffusions.csv"),
    ("commandes_entetes", "achats", "commandes_entetes_*.csv"),
    ("commandes_lignes", "achats", "commandes_lignes_*.csv"),
    ("receptions_entetes", "achats", "receptions_entetes_*.csv"),
    ("receptions_lignes", "achats", "receptions_lignes_*.csv"),
    ("ventes_entetes", "ventes", "ventes_entetes_*.csv"),
    ("ventes_lignes", "ventes", "ventes_lignes_*.csv"),
    ("inventaires", "stock", "inventaires_*.csv"),
    ("mouvements_stock", "stock", "mouvements_stock_*.csv"),
    ("verite.uplift_diffusions", "_verite_terrain", "uplift_diffusions.csv"),
    ("verite.ventes_perdues_mensuelles", "_verite_terrain", "ventes_perdues_mensuelles.csv"),
]


class ErreurIngestion(Exception):
    pass


def _colonnes(con: duckdb.DuckDBPyConnection, table: str) -> list[tuple[str, str]]:
    schema, nom = table.split(".") if "." in table else ("main", table)
    return con.execute(
        "SELECT column_name, data_type FROM information_schema.columns "
        "WHERE table_schema = ? AND table_name = ? ORDER BY ordinal_position", [schema, nom]).fetchall()


def _entete_et_lignes(f: Path) -> tuple[list[str], int]:
    with open(f, encoding="utf-8", newline="") as h:
        entete = h.readline().rstrip("\r\n").split(";")
        n = sum(1 for ligne in h if ligne.strip())
    return entete, n


def verifier_chemins(donnees: Path, base: Path) -> tuple[Path, Path]:
    donnees, base = Path(donnees).resolve(), Path(base).resolve()
    if not (donnees / "referentiels").is_dir():
        raise ErreurIngestion(f"{donnees} n'est pas un jeu de données du module 1 (dossier referentiels absent)")
    if base.suffix != ".duckdb":
        raise ErreurIngestion("la base doit avoir l'extension .duckdb")
    if base.is_symlink() or base.is_dir():
        raise ErreurIngestion(f"{base} est un lien ou un dossier : refusé")
    if donnees == base.parent or donnees in base.parent.parents:
        raise ErreurIngestion("la base ne doit pas être écrite à l'intérieur du dossier de données raw")
    return donnees, base


def charger(donnees: Path, base: Path, force: bool = False, journal=print) -> dict[str, int]:
    """Construit la base DuckDB à partir des CSV. Retourne le nombre de lignes par table."""
    donnees, base = verifier_chemins(donnees, base)
    if base.exists() and not force:
        raise ErreurIngestion(f"{base} existe déjà (utilise --force pour la reconstruire)")
    base.parent.mkdir(parents=True, exist_ok=True)
    tmp = base.with_name(base.name + ".construction")
    for f in (tmp, Path(str(tmp) + ".wal")):
        if f.exists() and f.is_file():
            f.unlink()

    compteurs: dict[str, int] = {}
    con = duckdb.connect(str(tmp))
    try:
        con.execute((ICI / "schema.sql").read_text(encoding="utf-8"))
        for table, dossier, motif in TABLES:
            fichiers = sorted((donnees / dossier).glob(motif))
            if not fichiers:
                raise ErreurIngestion(f"aucun fichier {dossier}/{motif}")
            cols = _colonnes(con, table)
            noms = [c for c, _ in cols]
            attendu = 0
            for f in fichiers:
                entete, n = _entete_et_lignes(f)
                if entete != noms:
                    raise ErreurIngestion(f"{f.name} : colonnes {entete} au lieu de {noms}")
                attendu += n
            # noms et types viennent de notre propre schéma (pas d'une saisie utilisateur)
            struct = "{" + ", ".join(f"'{c}': '{t}'" for c, t in cols) + "}"
            con.execute(
                f"INSERT INTO {table} SELECT * FROM read_csv($fichiers, delim=';', decimal_separator=',', "
                f"header=true, quote='\"', nullstr='', dateformat='%Y-%m-%d', columns={struct})",
                {"fichiers": [str(f) for f in fichiers]})
            n = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            if n != attendu:
                raise ErreurIngestion(f"{table} : {n} lignes chargées pour {attendu} lignes CSV")
            compteurs[table] = n
            journal(f"  {table:<36} {n:>10,} lignes ({len(fichiers)} fichier(s))".replace(",", " "))
        con.execute((ICI / "vues.sql").read_text(encoding="utf-8"))
        con.execute("CREATE TABLE _chargement (charge_le TIMESTAMP, source VARCHAR, nom_table VARCHAR, nb_lignes BIGINT)")
        maintenant = dt.datetime.now().replace(microsecond=0)
        con.executemany("INSERT INTO _chargement VALUES (?, ?, ?, ?)",
                        [(maintenant, str(donnees), t, n) for t, n in compteurs.items()])
        con.execute("CHECKPOINT")
    except Exception:
        con.close()
        tmp.unlink(missing_ok=True)
        raise
    con.close()
    os.replace(tmp, base)
    return compteurs
