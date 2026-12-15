#!/usr/bin/env python3
"""Évalue la phase 1 avec la vérité terrain de la phase 0.

Pour chaque erreur injectée, on regarde ce que la phase 1 en a fait
(rejetée, isolée, corrigée ou gardée) et on compare à l'action attendue.
On compte aussi les « fausses alertes » : lignes arrêtées alors qu'elles n'avaient pas d'erreur.

Ce script est le seul à lire _verite_terrain : la phase 1 elle-même ne la lit jamais.

Exemple :
    python phase1_extraction_controle/evaluer_controles.py --source data/brut_erreurs --controle data/controle_erreurs
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ACTION_DU_STATUT = {"REJETE": "REJETER", "ISOLE": "ISOLER", "CORRIGE": "CORRIGER", "GARDE": "GARDER"}


def lire_dossier(dossier: Path) -> pd.DataFrame:
    """Assemble les CSV d'un dossier (quarantaine/ ou isoles/) : fichier source + texte de la ligne + règle."""
    morceaux = [pd.read_csv(fichier, sep=";", dtype=str, keep_default_na=False,
                            usecols=["fichier_source", "ligne_source", "regle"])
                for fichier in sorted(dossier.glob("*.csv"))] if dossier.is_dir() else []
    return pd.concat(morceaux, ignore_index=True) if morceaux else pd.DataFrame(
        columns=["fichier_source", "ligne_source", "regle"])


def evaluer(dossier_source: Path, dossier_controle: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Renvoie (évaluation par type d'erreur, fausses alertes par règle)."""
    chemin_journal = dossier_source / "_verite_terrain" / "erreurs_injectees.csv"
    if not chemin_journal.is_file():
        raise SystemExit("Pas de journal d'erreurs : ce jeu a été construit sans --erreurs.")
    journal = pd.read_csv(chemin_journal, sep=";", dtype=str, keep_default_na=False)

    quarantaine = lire_dossier(dossier_controle / "quarantaine")
    isolees = lire_dossier(dossier_controle / "isoles")
    corrections = pd.read_csv(dossier_controle / "corrections.csv", sep=";", dtype=str, keep_default_na=False)
    regle_rejet = dict(zip(zip(quarantaine.fichier_source, quarantaine.ligne_source), quarantaine.regle))
    regle_isolement = dict(zip(zip(isolees.fichier_source, isolees.ligne_source), isolees.regle))
    regle_correction = dict(zip(zip(corrections.fichier_source, corrections.ligne_source), corrections.regle))

    statuts, regles = [], []
    for erreur in journal.itertuples():
        cle = (erreur.fichier, erreur.ligne_injectee)
        if cle in regle_rejet:
            statuts.append("REJETE"); regles.append(regle_rejet[cle])
        elif cle in regle_isolement:
            statuts.append("ISOLE"); regles.append(regle_isolement[cle])
        elif cle in regle_correction:
            statuts.append("CORRIGE"); regles.append(regle_correction[cle])
        else:
            statuts.append("GARDE"); regles.append("")
    journal["traitement_phase1"] = statuts
    journal["regle_phase1"] = regles
    journal["bien_traitee"] = journal.traitement_phase1.map(ACTION_DU_STATUT) == journal.action_attendue

    par_type = journal.groupby(["famille", "type_erreur", "action_attendue"]).agg(
        nombre=("code_erreur", "size"), bien_traitees=("bien_traitee", "sum"),
        regles_phase1=("regle_phase1", lambda regles_vues: " ".join(sorted(set(regles_vues) - {""})))).reset_index()
    par_type["taux_pourcent"] = (100 * par_type.bien_traitees / par_type.nombre).round(1)

    # Fausses alertes : lignes arrêtées ou corrigées qui ne viennent d'aucune erreur injectée.
    lignes_abimees = set(zip(journal.fichier, journal.ligne_injectee))
    arretees = pd.concat([quarantaine, isolees, corrections[["fichier_source", "ligne_source", "regle"]]],
                         ignore_index=True)
    fausses = arretees[[cle not in lignes_abimees for cle in zip(arretees.fichier_source, arretees.ligne_source)]]
    fausses_alertes = fausses.groupby("regle").size().rename("nombre").reset_index()
    return par_type, fausses_alertes


def main(arguments: list[str] | None = None) -> int:
    lecteur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    lecteur.add_argument("--source", type=Path, required=True, help="jeu de la phase 0 construit avec --erreurs")
    lecteur.add_argument("--controle", type=Path, required=True, help="dossier de sortie de la phase 1")
    options = lecteur.parse_args(arguments)
    par_type, fausses_alertes = evaluer(options.source, options.controle)
    par_type.to_csv(options.controle / "evaluation_verite_terrain.csv", sep=";", index=False, encoding="utf-8")
    pd.set_option("display.width", 160)
    print(par_type.to_string(index=False))
    total, bien = int(par_type.nombre.sum()), int(par_type.bien_traitees.sum())
    print(f"\nErreurs bien traitées : {bien} / {total} ({100 * bien / max(total, 1):.1f} %)")
    print(f"Fausses alertes : {int(fausses_alertes.nombre.sum()) if len(fausses_alertes) else 0}")
    if len(fausses_alertes):
        print(fausses_alertes.to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
