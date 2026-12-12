"""Calendrier : jours fériés français, jours d'ouverture, saisonnalité."""
from __future__ import annotations

import datetime as dt

import numpy as np


def paques(annee: int) -> dt.date:
    """Dimanche de Pâques (algorithme de Meeus/Jones/Butcher)."""
    a = annee % 19
    b, c = divmod(annee, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mois = (h + l - 7 * m + 114) // 31
    jour = (h + l - 7 * m + 114) % 31 + 1
    return dt.date(annee, mois, jour)


def jours_feries(annee: int) -> set[dt.date]:
    p = paques(annee)
    return {
        dt.date(annee, 1, 1), dt.date(annee, 5, 1), dt.date(annee, 5, 8),
        dt.date(annee, 7, 14), dt.date(annee, 8, 15), dt.date(annee, 11, 1),
        dt.date(annee, 11, 11), dt.date(annee, 12, 25),
        p + dt.timedelta(days=1),    # lundi de Pâques
        p + dt.timedelta(days=39),   # Ascension
        p + dt.timedelta(days=50),   # lundi de Pentecôte
    }


def construire_calendrier(debut: dt.date, n_jours: int):
    """Retourne (dates, ouvert[bool], jour_semaine, jour_annee)."""
    dates = [debut + dt.timedelta(days=i) for i in range(n_jours)]
    feries: set[dt.date] = set()
    for a in {d.year for d in dates}:
        feries |= jours_feries(a)
    ouvert = np.array([d.weekday() != 6 and d not in feries for d in dates])
    jsem = np.array([d.weekday() for d in dates])
    jan = np.array([d.timetuple().tm_yday for d in dates])
    return dates, ouvert, jsem, jan


# Saisonnalité par catégorie : (amplitude, jour du pic dans l'année)
SAISON = {
    "Solaire": (0.95, 196),
    "Anti-moustiques": (0.85, 205),
    "Rhume & hiver": (0.75, 15),
    "Allergies": (0.70, 120),
    "Minceur": (0.45, 130),
    "Compléments alimentaires": (0.25, 300),
    "Capillaire": (0.15, 280),
    "Soins visage": (0.12, 340),
    "Corps & hygiène": (0.10, 190),
}

# Poids du jour de la semaine (lundi..samedi ; dimanche fermé)
POIDS_JOUR = np.array([0.95, 0.95, 1.0, 1.0, 1.05, 1.15, 0.0])


def facteur_saison(categorie: str, jour_annee: np.ndarray) -> np.ndarray:
    amp, pic = SAISON.get(categorie, (0.05, 180))
    f = 1 + amp * np.cos(2 * np.pi * (jour_annee - pic) / 365.25)
    return np.clip(f, 0.08, None)
