#!/usr/bin/env python3
"""Génère les données raw parapharmacie v3.

Exemples :
    python module1_creation_donnees/generate.py --sortie data/raw                    # 20 pharmacies + test
    python module1_creation_donnees/generate.py --sortie data/essai --pharmacies 3   # petit échantillon
    python module1_creation_donnees/generate.py --sortie data/raw --force            # régénère un jeu existant
    python module1_creation_donnees/generate.py --sortie data/raw --anomalies        # avec erreurs réalistes (module 2)

Sécurité :
  * aucun accès réseau, aucune commande système, aucun eval ;
  * le script n'écrit que dans le dossier --sortie ;
  * un dossier existant n'est jamais vidé, sauf avec --force ET s'il contient
    le marqueur .dynproject3_dataset déposé par une génération précédente.
"""
from __future__ import annotations

import argparse
import datetime as dt
import shutil
import sys
from pathlib import Path

from generateur.config import Config
from generateur.anomalies import injecter_anomalies
from generateur.generer import generer

MARQUEUR = ".dynproject3_dataset"
SOUS_DOSSIERS = ["referentiels", "ventes", "achats", "stock", "marketing", "fournisseurs", "_verite_terrain"]


def preparer_sortie(sortie: Path, force: bool) -> None:
    sortie = sortie.resolve()
    if sortie == Path(sortie.anchor) or sortie == Path.home().resolve():
        raise SystemExit("Refus : choisis un sous-dossier dédié, pas la racine ni le dossier personnel.")
    if sortie.exists():
        if not sortie.is_dir():
            raise SystemExit(f"Refus : {sortie} existe et n'est pas un dossier.")
        contenu = [p for p in sortie.iterdir()]
        if contenu:
            if not force:
                raise SystemExit(f"Refus : {sortie} n'est pas vide (utilise --force pour régénérer un jeu existant).")
            if not (sortie / MARQUEUR).is_file():
                raise SystemExit(f"Refus : {sortie} ne contient pas de jeu généré par ce script ({MARQUEUR} absent).")
            for nom in SOUS_DOSSIERS:            # on ne supprime que ce que le script a créé
                p = sortie / nom
                if p.is_dir() and not p.is_symlink():
                    shutil.rmtree(p)
            (sortie / "manifeste.json").unlink(missing_ok=True)
    sortie.mkdir(parents=True, exist_ok=True)
    (sortie / MARQUEUR).write_text("Jeu de données généré par dynproject3/generate.py\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sortie", type=Path, required=True, help="dossier de sortie (créé si besoin)")
    ap.add_argument("--pharmacies", type=int, default=20)
    ap.add_argument("--produits", type=int, default=2000)
    ap.add_argument("--assortiment", type=int, default=1500)
    ap.add_argument("--debut", type=dt.date.fromisoformat, default=dt.date(2024, 12, 1))
    ap.add_argument("--fin", type=dt.date.fromisoformat, default=dt.date(2026, 11, 30))
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--lot", type=int, default=25, help="pharmacies simulées ensemble (mémoire)")
    ap.add_argument("--sans-pharmacie-test", action="store_true")
    ap.add_argument("--force", action="store_true", help="régénérer un jeu existant")
    ap.add_argument("--anomalies", type=float, nargs="?", const=1.0, default=None, metavar="MULTIPLICATEUR",
                    help="ajoute des anomalies réalistes (doublons, accents, dates futures...) pour tester le module 2 ; "
                         "1 = taux normal")
    a = ap.parse_args(argv)
    try:
        cfg = Config(n_pharmacies=a.pharmacies, n_produits=a.produits, n_assortiment=a.assortiment,
                     date_debut=a.debut, date_fin=a.fin, seed=a.seed, taille_lot=a.lot,
                     avec_pharmacie_test=not a.sans_pharmacie_test)
    except ValueError as e:
        ap.error(str(e))
    preparer_sortie(a.sortie, a.force)
    m = generer(cfg, a.sortie)
    if a.anomalies is not None:
        anomalies_injectees = injecter_anomalies(a.sortie, multiplicateur=a.anomalies, graine=a.seed)
        print(f"Anomalies injectées : {len(anomalies_injectees)} (liste : _verite_terrain/anomalies_injectees.csv)")
    print(f"Terminé en {m['duree_secondes']} s -> {a.sortie.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
