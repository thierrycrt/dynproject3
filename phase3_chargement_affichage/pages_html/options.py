"""Options et vérifications communes aux 3 scripts de pages HTML.

Sécurité :
  * la base est ouverte en lecture seule : les scripts ne peuvent rien modifier ;
  * un code (pharmacie, produit, emplacement) ne contient que des lettres, chiffres, « _ » et « - » ;
    il passe ensuite en paramètre SQL et sert à nommer le fichier, sans risque de sortir du dossier ;
  * le nombre de semaines est borné.
"""
from __future__ import annotations

import argparse
import os
import re
from pathlib import Path

import duckdb

DOSSIER_PROJET = Path(__file__).resolve().parents[2]
BASE_PAR_DEFAUT = Path(os.environ.get("DYNPROJECT_BASE", DOSSIER_PROJET / "data" / "dynproject3.duckdb"))
SORTIE_PAR_DEFAUT = DOSSIER_PROJET / "data" / "pages_html"
FORMAT_DES_CODES = re.compile(r"[A-Za-z0-9_-]{1,30}")
SEMAINES_MINIMUM, SEMAINES_MAXIMUM = 4, 260


class ErreurDeChoix(Exception):
    """Un choix de l'utilisateur est refusé (code inconnu, mauvais format…)."""


def code_valide(texte: str) -> str:
    """Vérifie le format d'un code et le met en majuscules (utilisé par argparse)."""
    if not FORMAT_DES_CODES.fullmatch(texte):
        raise argparse.ArgumentTypeError(f"code refusé : « {texte} » (lettres, chiffres, _ et - seulement)")
    return texte.upper()


def nombre_de_semaines(texte: str) -> int:
    if not texte.isdigit() or not SEMAINES_MINIMUM <= int(texte) <= SEMAINES_MAXIMUM:
        raise argparse.ArgumentTypeError(f"nombre de semaines entre {SEMAINES_MINIMUM} et {SEMAINES_MAXIMUM}")
    return int(texte)


def ajouter_options_communes(analyseur: argparse.ArgumentParser) -> None:
    analyseur.add_argument("--base", type=Path, default=BASE_PAR_DEFAUT,
                           help=f"base DuckDB de la phase 3 (défaut : {BASE_PAR_DEFAUT})")
    analyseur.add_argument("--pharmacie", type=code_valide,
                           help="code de la pharmacie, ex. PH0001 (défaut : la première hors pharmacie test)")
    analyseur.add_argument("--sortie", type=Path, default=SORTIE_PAR_DEFAUT,
                           help=f"dossier des pages (défaut : {SORTIE_PAR_DEFAUT})")
    analyseur.add_argument("--ouvrir", action="store_true", help="ouvre la ou les pages dans le navigateur")


def ouvrir_base(chemin: Path) -> duckdb.DuckDBPyConnection:
    """Ouvre la base en lecture seule, sans accès aux fichiers ni au réseau depuis le SQL."""
    chemin = Path(chemin)
    if chemin.suffix != ".duckdb" or not chemin.is_file():
        raise ErreurDeChoix(f"base introuvable : {chemin} (lancer d'abord charger.py)")
    return duckdb.connect(str(chemin), read_only=True, config={"enable_external_access": False})


# Tables de la phase 2 dont chaque page a besoin.
TABLES_MISES_EN_AVANT = ("fait_ventes_stock_semaine", "fait_diffusions", "fait_diffusions_semaine",
                         "analyse_semaines_mises_en_avant", "dim_assortiment", "dim_tarif_vente")
TABLES_RISQUE_RUPTURE = ("analyse_risque_rupture", "analyse_risque_rupture_synthese")
TABLES_PREVISION = ("analyse_prevision_ventes", "analyse_prevision_evaluation", "analyse_prevision_categories",
                    "fait_ventes_stock_semaine")


def verifier_tables(connexion, tables: tuple[str, ...]) -> None:
    """Refuse avec un message clair si la base a été construite avant l'ajout de ces tables."""
    presentes = {ligne[0] for ligne in connexion.execute("SELECT table_name FROM information_schema.tables").fetchall()}
    manquantes = [table for table in tables if table not in presentes]
    if manquantes:
        raise ErreurDeChoix(f"tables absentes de la base : {', '.join(manquantes)}. La base est trop ancienne : "
                            "relancer la phase 2 (transformer.py --remplacer) puis charger.py --remplacer")
