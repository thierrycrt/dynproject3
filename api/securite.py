"""Vérification de la clé API (en-tête X-API-Key) et du rôle.

  401 : clé absente ou inconnue ;
  403 : clé connue mais rôle insuffisant (une clé de lecture ne lance pas de phase).
Chaque refus est noté dans le journal d'audit.
La comparaison des clés se fait en temps constant : la durée ne révèle rien de la clé.
"""
from __future__ import annotations

import secrets
from dataclasses import dataclass

from fastapi import HTTPException, Request, Security, status
from fastapi.security import APIKeyHeader

ENTETE_CLE = "X-API-Key"
lecteur_entete = APIKeyHeader(name=ENTETE_CLE, auto_error=False,
                              description="Clé API (variable DYNPROJECT_API_CLES côté serveur)")


@dataclass(frozen=True)
class Utilisateur:
    nom: str
    role: str


def trouver_cle(valeur_recue: str | None, cles) -> Utilisateur | None:
    if not valeur_recue:
        return None
    trouve = None
    # On compare à toutes les clés, sans s'arrêter : même durée quelle que soit la clé.
    for cle in cles:
        if secrets.compare_digest(valeur_recue.encode(), cle.valeur.encode()):
            trouve = Utilisateur(cle.nom, cle.role)
    return trouve


def exiger_role(role_demande: str):
    """Dépendance FastAPI : vérifie la clé et le rôle, renvoie l'utilisateur."""

    def verifier(requete: Request, valeur_recue: str | None = Security(lecteur_entete)) -> Utilisateur:
        reglages = requete.app.state.reglages
        if reglages.sans_cle:
            # Mode local sans clé : tout est permis, au nom de « local » (visible dans le journal d'audit).
            return Utilisateur("local", "execution")
        journal = requete.app.state.journal_audit
        adresse = requete.client.host if requete.client else None
        utilisateur = trouver_cle(valeur_recue, reglages.cles)
        if utilisateur is None:
            journal.noter("ACCES_REFUSE", "inconnu", "REFUSEE", adresse, {"route": requete.url.path, "motif": "cle"})
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail=f"Clé API absente ou invalide (en-tête {ENTETE_CLE}).",
                                headers={"WWW-Authenticate": "ApiKey"})
        if role_demande == "execution" and utilisateur.role != "execution":
            journal.noter("ACCES_REFUSE", utilisateur.nom, "REFUSEE", adresse, {"route": requete.url.path, "motif": "role"})
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Cette clé ne permet que la lecture.")
        return utilisateur

    return verifier
