"""Regénère toutes les analyses V2 en une commande : pour chaque pharmacie
pages -> prévision -> rupture -> tuile.

Adaptation V3 : le schéma en étoile n'est plus construit ici. Il vient des phases 1 et 2 de la V3
(data/controle et data/entrepot), à lancer avant. Chaque étape d'analyse est lancée avec --pharmacie.
Chaque fichier produit porte le code et le nom de sa pharmacie
(ex. data/analyses_v2/ventes_TGs_PH0001_Pharmacie_des_Écoles.html). À la première erreur, tout s'arrête.

Suivi MLflow : tout.py ouvre une exécution dans l'expérience dynproject/tout (durée de chaque étape) et
transmet son identifiant aux scripts lancés (tag « lot ») : dans l'interface MLflow, filtrer avec
tags.lot = '<identifiant>' retrouve toutes les exécutions d'une même regénération.

Usage :
  python scripts/tout.py                              (toutes les pharmacies de l'entrepôt)
  python scripts/tout.py --pharmacie PH0001 PH0002    (seulement ces pharmacies)
  python scripts/tout.py --rapide                     (prévision sans l'importance des variables)
  python scripts/tout.py --sans-prevision             (saute la prévision, l'étape la plus longue)
  python scripts/tout.py --ouvrir                     (ouvre la page du parc et la tuile de chaque pharmacie)
"""
import argparse
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

try:
    import dynproject  # noqa: F401
except ModuleNotFoundError:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dynproject import suivi
from dynproject.chargement import ajouter_option_pharmacie

DOSSIER_SCRIPTS = Path(__file__).resolve().parent


def lancer(titre: str, script: str, *options: str, env: dict | None = None) -> float:
    """Lance un script ; rend sa durée en secondes."""
    print(f"\n{'=' * 78}\n{titre}  ->  python scripts/{script} {' '.join(options)}\n{'=' * 78}", flush=True)
    debut = time.perf_counter()
    r = subprocess.run([sys.executable, str(DOSSIER_SCRIPTS / script), *options], env=env)
    if r.returncode != 0:
        raise SystemExit(f"\nÉchec de l'étape « {titre} » (code {r.returncode}) : arrêt.")
    duree = time.perf_counter() - debut
    print(f"-> {titre} : {duree:.1f} s", flush=True)
    return duree


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ajouter_option_pharmacie(p, plusieurs=True)
    p.add_argument("--rapide", action="store_true", help="prévision sans l'importance des variables")
    p.add_argument("--sans-prevision", action="store_true", help="saute la prévision de la demande")
    p.add_argument("--ouvrir", action="store_true", help="ouvre la page du parc et la tuile à la fin")
    args = p.parse_args()
    ouvrir = ["--ouvrir"] if args.ouvrir else []

    debut = time.perf_counter()
    if not args.pharmacie:
        raise SystemExit("Aucune pharmacie : lancez d'abord les phases 1 et 2 de la V3 (data/entrepot).")
    with suivi.execution("tout", pharmacies=" ".join(args.pharmacie), rapide=args.rapide,
                         sans_prevision=args.sans_prevision) as s:
        lot = s.id or uuid.uuid4().hex                  # relie les exécutions MLflow des scripts lancés
        s.tags(lot=lot)
        env = {**os.environ, suivi.VARIABLE_LOT: lot}
        print(f"Lot : {lot}")
        for ph in args.pharmacie:
            o = ["--pharmacie", ph]
            etapes = [("1. Fiche produit", "moy_ventes_produit.py", o),
                      ("2. Fiches têtes de gondole", "moy_fiche_emplacement.py", ["--tous", *o]),
                      ("3. Page du parc d'écrans", "moy_ventes_tgs.py", [*o, *ouvrir])]
            if not args.sans_prevision:
                etapes.append(("4. Prévision de la demande", "predic_ventes.py",
                               [*o, *(["--rapide"] if args.rapide else [])]))
            etapes += [("5. Risque de rupture", "risque_rupture.py", o),
                       ("6. Tuile d'accueil", "generer_tuile.py", [*o, *ouvrir])]
            for titre, script, options in etapes:
                duree = lancer(f"{ph} · {titre}", script, *options, env=env)
                s.mesures({f"{Path(script).stem}_s": duree}, prefixe=f"{ph}/")
    print(f"\nTout est à jour en {time.perf_counter() - debut:.0f} s ({', '.join(args.pharmacie)}).")


if __name__ == "__main__":
    main()
