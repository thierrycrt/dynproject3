#!/usr/bin/env python3
"""Module 3 : statistiques descriptives sur la base DuckDB du module 2.

Produit un rapport HTML autonome (graphiques intégrés) et les tableaux en CSV.

Exemples (depuis la racine du dépôt) :
    python module3_statistiques/analyser.py --base data/dynproject3.duckdb --sortie data/statistiques
    python module3_statistiques/analyser.py --base data/dynproject3.duckdb --sortie data/statistiques --force
"""
from __future__ import annotations

import argparse
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from statistiques.rapport import construire_rapport  # noqa: E402

# Fichiers que ce script a le droit de remplacer avec --force.
FICHIERS_PRODUITS = ["rapport_statistiques.html", "tableaux"]


def preparer_dossier(dossier_sortie: Path, forcer: bool) -> None:
    """Crée le dossier de sortie. Refuse d'écraser un rapport existant sans --force."""
    dossier_sortie = dossier_sortie.resolve()
    if dossier_sortie in (Path(dossier_sortie.anchor), Path.home().resolve()):
        raise SystemExit("Refus : choisis un sous-dossier dédié.")
    deja_present = [nom for nom in FICHIERS_PRODUITS if (dossier_sortie / nom).exists()]
    if deja_present and not forcer:
        raise SystemExit(f"Refus : {dossier_sortie} contient déjà un rapport (utilise --force).")
    for nom in deja_present:
        chemin = dossier_sortie / nom
        if chemin.is_dir() and not chemin.is_symlink():
            shutil.rmtree(chemin)
        elif chemin.is_file():
            chemin.unlink()
    dossier_sortie.mkdir(parents=True, exist_ok=True)


def main(arguments: list[str] | None = None) -> int:
    lecteur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    lecteur.add_argument("--base", type=Path, required=True, help="base .duckdb produite par le module 2")
    lecteur.add_argument("--sortie", type=Path, required=True, help="dossier du rapport")
    lecteur.add_argument("--inclure-pharmacie-test", action="store_true", help="compter aussi PH0000")
    lecteur.add_argument("--force", action="store_true", help="remplacer un rapport existant")
    options = lecteur.parse_args(arguments)
    if options.base.suffix != ".duckdb" or not options.base.is_file():
        lecteur.error(f"{options.base} n'est pas une base .duckdb existante")
    debut = time.time()
    preparer_dossier(options.sortie, options.force)
    chemin_rapport = construire_rapport(options.base, options.sortie, options.inclure_pharmacie_test)
    print(f"Rapport : {chemin_rapport.resolve()} ({time.time() - debut:.1f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
