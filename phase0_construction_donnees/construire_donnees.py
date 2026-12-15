#!/usr/bin/env python3
"""Phase 0 : construit un jeu de données de parapharmacie réaliste.

Exemples :
    python phase0_construction_donnees/construire_donnees.py --sortie data/brut
    python phase0_construction_donnees/construire_donnees.py --sortie data/essai --pharmacies 3
    python phase0_construction_donnees/construire_donnees.py --sortie data/brut --remplacer

Sécurité :
  * pas d'accès réseau, pas de commande système ;
  * le script écrit uniquement dans le dossier --sortie ;
  * un dossier déjà rempli n'est vidé qu'avec --remplacer,
    et seulement s'il contient le fichier témoin laissé par ce script.
"""
from __future__ import annotations

import argparse
import datetime as dt
import shutil
import sys
from pathlib import Path

# Le dossier du script est ajouté au chemin pour trouver le paquet « construction ».
sys.path.insert(0, str(Path(__file__).resolve().parent))

from construction.ecriture import SOUS_DOSSIERS_AUTORISES  # noqa: E402
from construction.erreurs import FICHIER_JOURNAL, injecter_erreurs  # noqa: E402
from construction.orchestration import construire_jeu_de_donnees  # noqa: E402
from construction.parametres import Parametres  # noqa: E402

FICHIER_TEMOIN = "JEU_CONSTRUIT_PAR_PHASE0.txt"


def preparer_dossier_sortie(dossier_sortie: Path, remplacer: bool) -> None:
    """Vérifie le dossier de sortie avant d'écrire quoi que ce soit."""
    dossier = dossier_sortie.resolve()
    if dossier == Path(dossier.anchor) or dossier == Path.home().resolve():
        raise SystemExit("Refus : choisis un sous-dossier dédié, pas la racine ni le dossier personnel.")
    if dossier.exists():
        if not dossier.is_dir():
            raise SystemExit(f"Refus : {dossier} existe et n'est pas un dossier.")
        if any(dossier.iterdir()):
            if not remplacer:
                raise SystemExit(f"Refus : {dossier} n'est pas vide. Ajoute --remplacer pour reconstruire le jeu.")
            if not (dossier / FICHIER_TEMOIN).is_file():
                raise SystemExit(f"Refus : {dossier} ne vient pas de ce script ({FICHIER_TEMOIN} absent).")
            # On ne supprime que ce que le script a créé.
            for nom in SOUS_DOSSIERS_AUTORISES:
                sous_dossier = dossier / nom
                if sous_dossier.is_dir() and not sous_dossier.is_symlink():
                    shutil.rmtree(sous_dossier)
            (dossier / "manifeste.json").unlink(missing_ok=True)
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / FICHIER_TEMOIN).write_text("Jeu de données construit par phase0_construction_donnees.\n", encoding="utf-8")


def lire_arguments(arguments: list[str] | None) -> argparse.Namespace:
    lecteur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    lecteur.add_argument("--sortie", type=Path, required=True, help="dossier de sortie (créé si besoin)")
    lecteur.add_argument("--pharmacies", type=int, default=20, help="nombre de pharmacies, hors pharmacie test")
    lecteur.add_argument("--produits", type=int, default=2000, help="taille du catalogue")
    lecteur.add_argument("--assortiment", type=int, default=1500, help="produits référencés par pharmacie")
    lecteur.add_argument("--debut", type=dt.date.fromisoformat, default=dt.date(2024, 12, 1), help="AAAA-MM-JJ")
    lecteur.add_argument("--fin", type=dt.date.fromisoformat, default=dt.date(2026, 11, 30), help="AAAA-MM-JJ")
    lecteur.add_argument("--graine", type=int, default=42, help="même graine = mêmes fichiers")
    lecteur.add_argument("--sans-pharmacie-test", action="store_true")
    lecteur.add_argument("--remplacer", action="store_true", help="reconstruire un jeu existant")
    lecteur.add_argument("--erreurs", type=float, nargs="?", const=1.0, default=None, metavar="MULTIPLICATEUR",
                         help="ajoute des erreurs réalistes pour tester la phase 1 (1 = taux normal, 2 = double)")
    return lecteur.parse_args(arguments)


def main(arguments: list[str] | None = None) -> int:
    options = lire_arguments(arguments)
    try:
        parametres = Parametres(
            nombre_pharmacies=options.pharmacies, nombre_produits_catalogue=options.produits,
            nombre_produits_par_pharmacie=options.assortiment, date_debut=options.debut, date_fin=options.fin,
            graine_aleatoire=options.graine, avec_pharmacie_test=not options.sans_pharmacie_test)
    except ValueError as erreur:
        raise SystemExit(f"Paramètre invalide : {erreur}")
    if options.erreurs is not None and not 0 < options.erreurs <= 20:
        raise SystemExit("Paramètre invalide : --erreurs doit être entre 0 et 20")
    preparer_dossier_sortie(options.sortie, options.remplacer)
    resume = construire_jeu_de_donnees(parametres, options.sortie)
    if options.erreurs is not None:
        journal = injecter_erreurs(options.sortie, options.erreurs, options.graine)
        print(f"Erreurs injectées : {len(journal)} (liste : _verite_terrain/{FICHIER_JOURNAL})")
    print(f"Terminé en {resume['duree_secondes']} s : {options.sortie.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
