"""Lancement et suivi des exécutions de phases, en tâche de fond.

Règles :
  * une seule exécution à la fois (une deuxième demande reçoit le code 409) ;
  * chaque exécution a un identifiant, un statut, un journal et un résumé ;
  * chaque exécution est enregistrée dans data/api/executions/<identifiant>.json (gardée après un redémarrage) ;
  * chaque lancement et chaque fin sont notés dans le journal d'audit ;
  * pendant la phase 3 (remplacement de la base), les lectures répondent 503 « réessayer ».
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import re
import secrets
import threading
from pathlib import Path

from pydantic.alias_generators import to_camel

from . import phases

EN_COURS, TERMINEE, ERREUR, INTERROMPUE = "EN_COURS", "TERMINEE", "ERREUR", "INTERROMPUE"
LIGNES_MAX_DU_JOURNAL = 500
FORMAT_IDENTIFIANT = re.compile(r"^EXE-\d{8}-\d{6}-[0-9a-f]{4}$")
journal_serveur = logging.getLogger("dynproject3.api")


class ExecutionEnCours(Exception):
    """Une exécution tourne déjà."""


def en_camel(valeur):
    """Met les noms d'un dictionnaire (et des dictionnaires qu'il contient) en camelCase."""
    if isinstance(valeur, dict):
        return {to_camel(str(cle)): en_camel(contenu) for cle, contenu in valeur.items()}
    return valeur


def maintenant() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


class GestionnaireExecutions:
    def __init__(self, reglages, journal_audit, executeurs: dict | None = None) -> None:
        self.reglages = reglages
        self.journal_audit = journal_audit
        self.executeurs = executeurs or phases.EXECUTEURS
        self.dossier = reglages.dossier("api") / "executions"
        self.verrou_unique = threading.Lock()        # une seule exécution à la fois
        self.verrou_donnees = threading.Lock()       # protège le dictionnaire des exécutions
        self.base_en_remplacement = threading.Event()
        self.executions: dict[str, dict] = {}
        self.charger_historique()

    # ------------------------------------------------------------------
    # Historique
    # ------------------------------------------------------------------
    def charger_historique(self) -> None:
        """Relit les exécutions enregistrées. Une exécution « en cours » au redémarrage a été interrompue."""
        if not self.dossier.is_dir():
            return
        for fichier in sorted(self.dossier.glob("EXE-*.json")):
            execution = json.loads(fichier.read_text(encoding="utf-8"))
            if execution["statut"] == EN_COURS:
                execution["statut"] = INTERROMPUE
            self.executions[execution["identifiant"]] = execution

    def enregistrer(self, execution: dict) -> None:
        self.dossier.mkdir(parents=True, exist_ok=True)
        chemin = self.dossier / f"{execution['identifiant']}.json"
        chemin.write_text(json.dumps(execution, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    def lire(self, identifiant: str) -> dict | None:
        with self.verrou_donnees:
            execution = self.executions.get(identifiant)
            return dict(execution) if execution else None

    def dernieres(self, nombre: int) -> list[dict]:
        with self.verrou_donnees:
            triees = sorted(self.executions.values(), key=lambda execution: execution["identifiant"], reverse=True)
            return [dict(execution) for execution in triees[:nombre]]

    # ------------------------------------------------------------------
    # Lancement
    # ------------------------------------------------------------------
    def lancer(self, numeros_phases: list[int], parametres: dict, utilisateur: str, adresse: str | None) -> dict:
        """Lance une ou plusieurs phases à la suite. Renvoie l'exécution créée (statut EN_COURS)."""
        action = "LANCER_CHAINE" if len(numeros_phases) > 1 else f"LANCER_PHASE_{numeros_phases[0]}"
        # Noms en camelCase, comme le reste du JSON lu par le front Angular.
        parametres_journal = {to_camel(cle): str(valeur) for cle, valeur in parametres.items() if valeur is not None}
        if not self.verrou_unique.acquire(blocking=False):
            self.journal_audit.noter(action, utilisateur, "REFUSEE", adresse,
                                     {**parametres_journal, "motif": "une exécution est déjà en cours"})
            raise ExecutionEnCours()
        horodatage = dt.datetime.now()
        execution = {
            "identifiant": f"EXE-{horodatage:%Y%m%d-%H%M%S}-{secrets.token_hex(2)}",
            "phases": numeros_phases, "action": action, "utilisateur": utilisateur,
            "parametres": parametres_journal, "statut": EN_COURS, "phase_en_cours": None,
            "debut": maintenant(), "fin": None, "duree_secondes": None,
            "journal": [], "resumes": {}, "message_erreur": None,
        }
        with self.verrou_donnees:
            self.executions[execution["identifiant"]] = execution
        self.enregistrer(execution)
        self.journal_audit.noter(action, utilisateur, "ACCEPTEE", adresse, parametres_journal, execution["identifiant"])
        tache = threading.Thread(target=self.executer, args=(execution, parametres, adresse), daemon=True,
                                 name=execution["identifiant"])
        tache.start()
        return dict(execution)

    def executer(self, execution: dict, parametres: dict, adresse: str | None) -> None:
        """Tourne en tâche de fond. Libère toujours le verrou à la fin."""
        debut = dt.datetime.now()

        def afficher(message: str) -> None:
            with self.verrou_donnees:
                if len(execution["journal"]) < LIGNES_MAX_DU_JOURNAL:
                    execution["journal"].append(f"{dt.datetime.now():%H:%M:%S} {message.strip()}")

        # Par défaut : erreur imprévue. Remplacé ci-dessous si tout se passe bien ou si l'erreur est connue.
        statut, message = ERREUR, "Erreur inattendue. Voir le journal du serveur."
        try:
            for numero in execution["phases"]:
                with self.verrou_donnees:
                    execution["phase_en_cours"] = numero
                afficher(f"--- Phase {numero} : {phases.NOMS_DES_PHASES[numero]}")
                if numero == 3:
                    self.base_en_remplacement.set()
                try:
                    resume = self.executeurs[numero](self.reglages, parametres, afficher)
                finally:
                    self.base_en_remplacement.clear()
                with self.verrou_donnees:
                    execution["resumes"][str(numero)] = en_camel(resume)
                self.enregistrer(execution)
            statut, message = TERMINEE, None
        except (SystemExit, ValueError, FileNotFoundError) as erreur:
            # Erreurs prévues (dossier absent, paramètre refusé) : le message est utile à l'utilisateur.
            statut, message = ERREUR, self.message_lisible(str(erreur))
        except Exception:
            # Erreur imprévue : le détail reste dans le journal du serveur.
            journal_serveur.exception("Erreur pendant %s", execution["identifiant"])
        finally:
            with self.verrou_donnees:
                execution["statut"] = statut
                execution["message_erreur"] = message
                execution["phase_en_cours"] = None
                execution["fin"] = maintenant()
                execution["duree_secondes"] = round((dt.datetime.now() - debut).total_seconds(), 1)
            self.enregistrer(execution)
            self.journal_audit.noter(execution["action"], execution["utilisateur"], execution["statut"], adresse,
                                     execution["parametres"], execution["identifiant"])
            self.verrou_unique.release()

    def message_lisible(self, message: str) -> str:
        """Remplace le chemin complet du dossier de données par « data » : rien d'interne n'est envoyé."""
        return message.replace(str(self.reglages.dossier_donnees), "data")
