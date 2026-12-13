#!/usr/bin/env python3
"""Module 2 : extraction et contrôle des données raw du module 1 dans une base DuckDB.

Étapes :
  1. copie brute de chaque fichier, jamais modifiée (schéma « brut », empreinte SHA-256) ;
  2. contrôles techniques, doublons, contrôles métier, références ;
  3. lignes valides -> tables ; lignes refusées -> quarantaine (avec le motif) ; rien n'est jeté ;
  4. contrôles d'intégrité et rapport qualité HTML.

Exemples (depuis la racine du dépôt) :
    python module2_stockage/charger.py --donnees data/raw --base data/dynproject3.duckdb
    python module2_stockage/charger.py --donnees data/raw --base data/dynproject3.duckdb --force
    python module2_stockage/charger.py --base data/dynproject3.duckdb --rejouer          # contrôles seuls
    python module2_stockage/charger.py --base data/dynproject3.duckdb --verifier-seulement

Code retour : 0 si la base est cohérente, 1 sinon.
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stockage.ingestion import ErreurIngestion, charger, rejouer  # noqa: E402
from stockage.qualite import ecrire_rapport_qualite  # noqa: E402
from stockage.verification import verifier  # noqa: E402


def main(arguments: list[str] | None = None) -> int:
    lecteur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    lecteur.add_argument("--donnees", type=Path, help="dossier raw produit par le module 1")
    lecteur.add_argument("--base", type=Path, required=True, help="fichier .duckdb à créer")
    lecteur.add_argument("--force", action="store_true", help="reconstruire une base existante")
    lecteur.add_argument("--rejouer", action="store_true",
                         help="refaire les contrôles à partir de la copie brute de la base (CSV non relus)")
    lecteur.add_argument("--verifier-seulement", action="store_true", help="contrôler une base existante sans recharger")
    lecteur.add_argument("--date-extraction", type=dt.date.fromisoformat, default=None,
                         help="date de l'extraction AAAA-MM-JJ (défaut : aujourd'hui) ; au-delà, une date est future")
    lecteur.add_argument("--rapport-qualite", type=Path, default=None,
                         help="fichier HTML du rapport qualité (défaut : rapport_qualite.html à côté de la base)")
    options = lecteur.parse_args(arguments)
    debut = time.time()

    try:
        if options.rejouer:
            print(f"Rejeu des contrôles sur {options.base}")
            rejouer(options.base, options.date_extraction)
        elif not options.verifier_seulement:
            if options.donnees is None:
                lecteur.error("--donnees est obligatoire pour charger")
            print(f"Extraction de {options.donnees} -> {options.base}")
            charger(options.donnees, options.base, force=options.force, date_extraction=options.date_extraction)
        elif not options.base.is_file():
            lecteur.error(f"{options.base} introuvable")
    except ErreurIngestion as erreur:
        print(f"ERREUR : {erreur}", file=sys.stderr)
        return 1

    print("\nContrôles d'intégrité :")
    tout_est_correct = True
    for code, libelle, nombre in verifier(options.base):
        tout_est_correct &= nombre == 0
        print(f"  [{'OK ' if nombre == 0 else 'KO '}] {code} {libelle} : {nombre}")

    chemin_rapport = options.rapport_qualite or options.base.with_name("rapport_qualite.html")
    if chemin_rapport.suffix.lower() != ".html":
        lecteur.error("--rapport-qualite doit être un fichier .html")
    ecrire_rapport_qualite(options.base, chemin_rapport)
    print(f"\nRapport qualité : {chemin_rapport.resolve()}")
    print(f"{'BASE COHÉRENTE' if tout_est_correct else 'INCOHÉRENCES DÉTECTÉES'} ({time.time() - debut:.1f} s)")
    return 0 if tout_est_correct else 1


if __name__ == "__main__":
    sys.exit(main())
