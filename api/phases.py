"""Exécution de chaque phase, en appelant directement les fonctions déjà testées des phases 0 à 3.

Pas de commande système : tout se passe dans le même programme Python.
Les dossiers sont toujours les dossiers fixes du projet (data/brut, data/controle, data/entrepot, data/dynproject3.duckdb).
"""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

DOSSIER_PROJET = Path(__file__).resolve().parent.parent
for sous_dossier in ("phase0_construction_donnees", "phase1_extraction_controle", "phase2_transformation",
                     "phase3_chargement_affichage"):
    if str(DOSSIER_PROJET / sous_dossier) not in sys.path:
        sys.path.insert(0, str(DOSSIER_PROJET / sous_dossier))

import charger  # noqa: E402  (phase 3, vérification des chemins)
import construire_donnees  # noqa: E402  (phase 0, préparation du dossier)
import extraire_et_controler  # noqa: E402  (phase 1, vérification des dossiers)
import transformer  # noqa: E402  (phase 2, vérification des dossiers)
from chargement.chargement import charger_base  # noqa: E402
from construction.erreurs import injecter_erreurs  # noqa: E402
from construction.orchestration import construire_jeu_de_donnees  # noqa: E402
from construction.parametres import Parametres  # noqa: E402
from controle.orchestration import executer_phase1  # noqa: E402
from transformation.execution import executer_phase2  # noqa: E402

NOMS_DES_PHASES = {0: "Construction des données", 1: "Extraction et contrôle", 2: "Transformation", 3: "Chargement"}


def executer_phase0(reglages, parametres: dict, afficher) -> dict:
    """Construit data/brut. Le dossier est remplacé s'il vient déjà de la phase 0."""
    parametres_phase0 = Parametres(
        nombre_pharmacies=parametres["nombre_pharmacies"],
        nombre_produits_catalogue=parametres["nombre_produits"],
        nombre_produits_par_pharmacie=parametres["nombre_produits_par_pharmacie"],
        date_debut=parametres["date_debut"], date_fin=parametres["date_fin"],
        graine_aleatoire=parametres["graine"], avec_pharmacie_test=parametres["avec_pharmacie_test"])
    dossier = reglages.dossier("brut")
    construire_donnees.preparer_dossier_sortie(dossier, remplacer=True)
    resume = construire_jeu_de_donnees(parametres_phase0, dossier, afficher=afficher)
    if parametres.get("multiplicateur_erreurs"):
        journal = injecter_erreurs(dossier, parametres["multiplicateur_erreurs"], parametres["graine"])
        afficher(f"Erreurs injectées : {len(journal)}")
        resume["totaux"]["erreurs_injectees"] = len(journal)
    return {"totaux": resume["totaux"], "duree_secondes": resume["duree_secondes"]}


def executer_phase1_api(reglages, parametres: dict, afficher) -> dict:
    source, sortie = reglages.dossier("brut"), reglages.dossier("controle")
    extraire_et_controler.verifier_dossiers(source, sortie, remplacer=True)
    date_extraction = parametres.get("date_extraction") or dt.date.today()
    manifeste = executer_phase1(source, sortie, date_extraction, afficher=afficher)
    return {cle: manifeste[cle] for cle in ("lignes_lues", "lignes_propres", "lignes_isolees", "lignes_rejetees",
                                            "valeurs_corrigees", "duree_secondes")}


def executer_phase2_api(reglages, _parametres: dict, afficher) -> dict:
    controle, sortie = reglages.dossier("controle"), reglages.dossier("entrepot")
    transformer.verifier_dossiers(controle, sortie, remplacer=True)
    manifeste = executer_phase2(controle, sortie, afficher=afficher)
    return {"nombre_tables": len(manifeste["tables"]), "duree_secondes": manifeste["duree_secondes"]}


def executer_phase3(reglages, _parametres: dict, afficher) -> dict:
    entrepot, base = reglages.dossier("entrepot"), reglages.chemin_base
    charger.verifier_chemins(entrepot, base, remplacer=True)
    resume = charger_base(entrepot, reglages.dossier("controle"), base, afficher=afficher)
    return {"nombre_tables": resume["tables"], "duree_secondes": resume["duree_secondes"]}


# Numéro de phase -> fonction qui l'exécute.
EXECUTEURS = {0: executer_phase0, 1: executer_phase1_api, 2: executer_phase2_api, 3: executer_phase3}
