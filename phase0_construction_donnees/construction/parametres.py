"""Paramètres de la construction des données.

Chaque paramètre est vérifié dès la création.
Une valeur hors bornes arrête le programme avant toute écriture.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

# Code de la pharmacie test : données régulières, faciles à vérifier à la main.
CODE_PHARMACIE_TEST = "PH0000"


@dataclass(frozen=True)
class Parametres:
    nombre_pharmacies: int = 20          # pharmacies simulées, hors pharmacie test
    nombre_produits_catalogue: int = 2000
    nombre_produits_par_pharmacie: int = 1500
    date_debut: dt.date = dt.date(2024, 12, 1)
    date_fin: dt.date = dt.date(2026, 11, 30)
    graine_aleatoire: int = 42           # même graine = mêmes fichiers
    avec_pharmacie_test: bool = True

    def __post_init__(self) -> None:
        if not 0 <= self.nombre_pharmacies <= 500:
            raise ValueError("nombre_pharmacies doit être entre 0 et 500")
        if not 50 <= self.nombre_produits_catalogue <= 20000:
            raise ValueError("nombre_produits_catalogue doit être entre 50 et 20000")
        if not 10 <= self.nombre_produits_par_pharmacie <= self.nombre_produits_catalogue:
            raise ValueError("nombre_produits_par_pharmacie doit être entre 10 et la taille du catalogue")
        if self.date_fin <= self.date_debut:
            raise ValueError("date_fin doit être après date_debut")
        if (self.date_fin - self.date_debut).days > 366 * 6:
            raise ValueError("la période est limitée à 6 ans")
        if not 0 <= self.graine_aleatoire < 2**32:
            raise ValueError("graine_aleatoire doit être un entier positif")
        if self.nombre_pharmacies == 0 and not self.avec_pharmacie_test:
            raise ValueError("il faut au moins une pharmacie")

    @property
    def nombre_jours(self) -> int:
        """Nombre de jours de la période, bornes comprises."""
        return (self.date_fin - self.date_debut).days + 1
