"""Lance la chaîne du projet : phase 1 (contrôle), phase 2 (transformation), phase 3 (chargement de la base).

Usage, depuis la racine du projet (Linux ou Windows) :
    python lancer_chaine.py                 # phases 1 -> 2 -> 3 : après l'arrivée de nouvelles lignes dans data/brut
    python lancer_chaine.py --depuis 2      # phases 2 -> 3      : après une modification du code de la phase 2
    python lancer_chaine.py --depuis 3      # phase 3 seule      : après une modification du chargement

Quelle phase lancer ?
  * nouvelles lignes dans data/brut : toujours depuis la phase 1, car seule la phase 1 lit data/brut ;
  * la phase 2 lit data/controle (résultat de la phase 1), la phase 3 lit data/entrepot (résultat de la phase 2) ;
  * le tableau de bord et l'API lisent seulement la base : sans la phase 3, rien ne change à l'écran.

Sécurité :
  * chaque phase garde ses propres vérifications (dossiers attendus, fichiers témoins, refus de la racine) ;
  * la chaîne s'arrête à la première phase en erreur : les phases suivantes ne sont pas lancées ;
  * aucune commande système n'est lancée : les phases sont appelées directement en Python.

Arrêter le tableau de bord avant de lancer : sous Windows, une base ouverte ne peut pas être remplacée.
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
import time
from pathlib import Path

DOSSIER_PROJET = Path(__file__).resolve().parent

# Les scripts de chaque phase sont dans leur dossier : on ajoute ces dossiers au chemin Python.
for sous_dossier in ("phase1_extraction_controle", "phase2_transformation", "phase3_chargement_affichage"):
    if str(DOSSIER_PROJET / sous_dossier) not in sys.path:
        sys.path.insert(0, str(DOSSIER_PROJET / sous_dossier))

import charger  # noqa: E402  (phase 3)
import extraire_et_controler  # noqa: E402  (phase 1)
import transformer  # noqa: E402  (phase 2)

NOMS_DES_PHASES = {1: "Extraction et contrôle", 2: "Transformation", 3: "Chargement de la base"}


def options_des_phases(dossier_donnees: Path, date_extraction: dt.date) -> dict[int, list[str]]:
    """Les options de chaque phase, avec les dossiers fixes du projet (comme dans le README)."""
    brut = dossier_donnees / "brut"
    controle = dossier_donnees / "controle"
    entrepot = dossier_donnees / "entrepot"
    base = dossier_donnees / "dynproject3.duckdb"
    return {
        1: ["--source", str(brut), "--sortie", str(controle), "--remplacer",
            "--date-extraction", date_extraction.isoformat()],
        2: ["--controle", str(controle), "--sortie", str(entrepot), "--remplacer"],
        3: ["--entrepot", str(entrepot), "--controle", str(controle), "--base", str(base), "--remplacer"],
    }


# Numéro de phase -> fonction main du script de la phase.
SCRIPTS_DES_PHASES = {1: extraire_et_controler.main, 2: transformer.main, 3: charger.main}


def lancer_phase(numero: int, options: list[str]) -> bool:
    """Lance une phase. Renvoie True si elle a réussi, False sinon (le message d'erreur est affiché)."""
    print(f"\n=== Phase {numero} : {NOMS_DES_PHASES[numero]} ===")
    try:
        code_retour = SCRIPTS_DES_PHASES[numero](options)
    except SystemExit as refus:
        # Les phases refusent par SystemExit avec un message (par exemple : « lance d'abord la phase 1 »).
        if refus.code not in (None, 0):
            print(refus.code if isinstance(refus.code, str) else f"Arrêt avec le code {refus.code}.")
            return False
        return True
    return code_retour in (None, 0)


def main(arguments: list[str] | None = None) -> int:
    lecteur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    lecteur.add_argument("--depuis", type=int, choices=[1, 2, 3], default=1,
                         help="première phase à lancer (1, 2 ou 3) ; les suivantes sont lancées ensuite (défaut : 1)")
    lecteur.add_argument("--donnees", type=Path, default=DOSSIER_PROJET / "data",
                         help="dossier des données du projet (défaut : data/ à la racine du projet)")
    lecteur.add_argument("--date-extraction", type=dt.date.fromisoformat, default=dt.date.today(),
                         help="phase 1 : AAAA-MM-JJ, une date après celle-ci est « dans le futur » (défaut : aujourd'hui)")
    options = lecteur.parse_args(arguments)

    dossier_donnees = options.donnees.resolve()
    if not dossier_donnees.is_dir():
        print(f"Refus : le dossier de données {dossier_donnees} n'existe pas.")
        return 1

    phases_a_lancer = [numero for numero in (1, 2, 3) if numero >= options.depuis]
    print(f"Chaîne dynproject3 : phases {' -> '.join(str(numero) for numero in phases_a_lancer)}")
    print(f"Données : {dossier_donnees}")
    print("Rappel : arrête le tableau de bord avant (sous Windows, une base ouverte ne peut pas être remplacée).")

    heure_depart = time.time()
    options_par_phase = options_des_phases(dossier_donnees, options.date_extraction)
    for numero in phases_a_lancer:
        if not lancer_phase(numero, options_par_phase[numero]):
            print(f"\nÉchec de la phase {numero} ({NOMS_DES_PHASES[numero]}) : les phases suivantes ne sont pas lancées.")
            return 1

    duree = round(time.time() - heure_depart, 1)
    print(f"\nChaîne terminée en {duree} s. Tableau de bord :")
    print("  streamlit run phase3_chargement_affichage/tableau_de_bord.py --server.address 127.0.0.1")
    return 0


if __name__ == "__main__":
    sys.exit(main())
