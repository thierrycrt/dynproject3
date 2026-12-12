"""Paramètres du générateur de données raw parapharmacie (v3).

Toutes les valeurs sont validées à la création : un paramètre hors bornes
lève une ValueError avant toute écriture sur disque.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

CODE_PHARMACIE_TEST = "PH0000"


@dataclass(frozen=True)
class Config:
    n_pharmacies: int = 20           # pharmacies "réelles" (hors pharmacie test)
    n_produits: int = 2000           # taille du catalogue
    n_assortiment: int = 1500        # produits référencés par pharmacie (tirage aléatoire)
    date_debut: dt.date = dt.date(2024, 12, 1)
    date_fin: dt.date = dt.date(2026, 11, 30)
    seed: int = 42
    taille_lot: int = 25             # pharmacies simulées ensemble (mémoire / vitesse)
    avec_pharmacie_test: bool = True
    tg_min: int = 3                  # têtes de gondole par pharmacie
    tg_max: int = 8

    def __post_init__(self) -> None:
        if not 0 <= self.n_pharmacies <= 5000:
            raise ValueError("n_pharmacies doit être entre 0 et 5000")
        if not 50 <= self.n_produits <= 20000:
            raise ValueError("n_produits doit être entre 50 et 20000")
        if not 10 <= self.n_assortiment <= self.n_produits:
            raise ValueError("n_assortiment doit être entre 10 et n_produits")
        if self.date_fin <= self.date_debut:
            raise ValueError("date_fin doit être postérieure à date_debut")
        if (self.date_fin - self.date_debut).days > 366 * 6:
            raise ValueError("période limitée à 6 ans")
        if not 1 <= self.taille_lot <= 200:
            raise ValueError("taille_lot doit être entre 1 et 200")
        if not 1 <= self.tg_min <= self.tg_max <= 20:
            raise ValueError("bornes de têtes de gondole invalides")
        if self.n_pharmacies == 0 and not self.avec_pharmacie_test:
            raise ValueError("aucune pharmacie à générer")

    @property
    def n_jours(self) -> int:
        return (self.date_fin - self.date_debut).days + 1
