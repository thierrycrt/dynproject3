"""Journal d'audit : qui a fait quoi, quand, avec quel résultat.

Une ligne JSON par événement, ajoutée à la fin du fichier. Rien n'est jamais effacé.
La clé secrète n'est jamais écrite : seulement le nom qui lui est associé.
"""
from __future__ import annotations

import datetime as dt
import json
import threading
from collections import deque
from pathlib import Path


class JournalAudit:
    def __init__(self, chemin: Path) -> None:
        self.chemin = chemin
        self.verrou = threading.Lock()      # deux requêtes n'écrivent jamais en même temps

    def noter(self, action: str, utilisateur: str, resultat: str, adresse: str | None = None,
              parametres: dict | None = None, identifiant_execution: str | None = None) -> dict:
        evenement = {
            "horodatage": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "utilisateur": utilisateur,
            "action": action,
            "parametres": parametres or {},
            "identifiantExecution": identifiant_execution,
            "resultat": resultat,
            "adresse": adresse,
        }
        with self.verrou:
            self.chemin.parent.mkdir(parents=True, exist_ok=True)
            with self.chemin.open("a", encoding="utf-8") as fichier:
                fichier.write(json.dumps(evenement, ensure_ascii=False) + "\n")
        return evenement

    def derniers(self, nombre: int) -> list[dict]:
        """Les « nombre » derniers événements, du plus récent au plus ancien."""
        if not self.chemin.is_file():
            return []
        with self.verrou, self.chemin.open(encoding="utf-8") as fichier:
            fin_du_fichier = deque(fichier, maxlen=nombre)
        return [json.loads(ligne) for ligne in reversed(fin_du_fichier)]
