#!/usr/bin/env python3
"""Module 2 : charge les CSV raw du module 1 dans une base DuckDB, puis contrôle son intégrité.

Exemples (depuis la racine du dépôt) :
    python module2_stockage/charger.py --donnees data/raw --base data/dynproject3.duckdb
    python module2_stockage/charger.py --donnees data/raw --base data/dynproject3.duckdb --force
    python module2_stockage/charger.py --base data/dynproject3.duckdb --verifier-seulement

Code retour : 0 si la base est chargée et cohérente, 1 sinon.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stockage.ingestion import ErreurIngestion, charger  # noqa: E402
from stockage.verification import verifier  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--donnees", type=Path, help="dossier raw produit par le module 1")
    ap.add_argument("--base", type=Path, required=True, help="fichier .duckdb à créer")
    ap.add_argument("--force", action="store_true", help="reconstruire une base existante")
    ap.add_argument("--verifier-seulement", action="store_true", help="contrôler une base existante sans recharger")
    a = ap.parse_args(argv)
    t0 = time.time()
    if not a.verifier_seulement:
        if a.donnees is None:
            ap.error("--donnees est obligatoire pour charger")
        print(f"Chargement de {a.donnees} -> {a.base}")
        try:
            charger(a.donnees, a.base, force=a.force)
        except ErreurIngestion as e:
            print(f"ERREUR : {e}", file=sys.stderr)
            return 1
    elif not a.base.is_file():
        ap.error(f"{a.base} introuvable")
    print("\nContrôles d'intégrité :")
    ok = True
    for code, lib, n in verifier(a.base):
        ok &= n == 0
        print(f"  [{'OK ' if n == 0 else 'KO '}] {code} {lib} : {n}")
    print(f"\n{'BASE COHÉRENTE' if ok else 'INCOHÉRENCES DÉTECTÉES'} ({time.time() - t0:.1f} s)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
