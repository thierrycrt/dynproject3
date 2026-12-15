"""Calendrier : jours fériés, jours d'ouverture et saisonnalité des ventes."""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd


def date_de_paques(annee: int) -> dt.date:
    """Calcule le dimanche de Pâques (méthode de Meeus)."""
    cycle_lunaire = annee % 19
    siecle, annee_du_siecle = divmod(annee, 100)
    bissextile_siecle, reste_siecle = divmod(siecle, 4)
    correction_lune = (siecle + 8) // 25
    correction_soleil = (siecle - correction_lune + 1) // 3
    epacte = (19 * cycle_lunaire + siecle - bissextile_siecle - correction_soleil + 15) % 30
    bissextile_annee, reste_annee = divmod(annee_du_siecle, 4)
    jour_semaine = (32 + 2 * reste_siecle + 2 * bissextile_annee - epacte - reste_annee) % 7
    correction_finale = (cycle_lunaire + 11 * epacte + 22 * jour_semaine) // 451
    position = epacte + jour_semaine - 7 * correction_finale + 114
    return dt.date(annee, position // 31, position % 31 + 1)


def jours_feries(annee: int) -> set[dt.date]:
    """Renvoie les 11 jours fériés français de l'année."""
    paques = date_de_paques(annee)
    return {
        dt.date(annee, 1, 1), dt.date(annee, 5, 1), dt.date(annee, 5, 8),
        dt.date(annee, 7, 14), dt.date(annee, 8, 15), dt.date(annee, 11, 1),
        dt.date(annee, 11, 11), dt.date(annee, 12, 25),
        paques + dt.timedelta(days=1),    # lundi de Pâques
        paques + dt.timedelta(days=39),   # Ascension
        paques + dt.timedelta(days=50),   # lundi de Pentecôte
    }


def construire_calendrier(date_debut: dt.date, nombre_jours: int) -> pd.DataFrame:
    """Une ligne par jour : date, ouverture, jour de la semaine, jour de l'année.

    La pharmacie est fermée le dimanche et les jours fériés.
    """
    dates = [date_debut + dt.timedelta(days=numero_jour) for numero_jour in range(nombre_jours)]
    feries: set[dt.date] = set()
    for annee in {date.year for date in dates}:
        feries |= jours_feries(annee)
    calendrier = pd.DataFrame({"date": dates})
    calendrier["jour_semaine"] = [date.weekday() for date in dates]          # 0 = lundi
    calendrier["jour_annee"] = [date.timetuple().tm_yday for date in dates]
    calendrier["est_ouvert"] = [date.weekday() != 6 and date not in feries for date in dates]
    calendrier["est_fin_de_mois"] = [(date + dt.timedelta(days=1)).day == 1 for date in dates]
    calendrier["mois"] = [f"{date:%Y-%m}" for date in dates]
    # Pour chaque jour : premier jour ouvert à partir de ce jour (utile pour les livraisons).
    prochain_jour_ouvert = np.full(nombre_jours, nombre_jours, dtype=np.int64)
    suivant = nombre_jours
    for numero_jour in range(nombre_jours - 1, -1, -1):
        if calendrier["est_ouvert"].iat[numero_jour]:
            suivant = numero_jour
        prochain_jour_ouvert[numero_jour] = suivant
    calendrier["prochain_jour_ouvert"] = prochain_jour_ouvert
    return calendrier


# Saisonnalité par catégorie : (amplitude, jour de l'année du pic).
# Exemple : le solaire culmine mi-juillet, le rhume mi-janvier.
SAISONNALITE_PAR_CATEGORIE = {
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
SAISONNALITE_PAR_DEFAUT = (0.05, 180)

# Poids des ventes selon le jour : lundi à samedi. Le dimanche est fermé.
POIDS_JOUR_SEMAINE = np.array([0.95, 0.95, 1.0, 1.0, 1.05, 1.15, 0.0])


def facteur_saisonnier(categorie: str, jours_annee: np.ndarray) -> np.ndarray:
    """Multiplicateur de demande selon la saison (1 = demande normale)."""
    amplitude, jour_du_pic = SAISONNALITE_PAR_CATEGORIE.get(categorie, SAISONNALITE_PAR_DEFAUT)
    facteur = 1 + amplitude * np.cos(2 * np.pi * (np.asarray(jours_annee) - jour_du_pic) / 365.25)
    # On garde un minimum de ventes même hors saison.
    return np.clip(facteur, 0.08, None)
