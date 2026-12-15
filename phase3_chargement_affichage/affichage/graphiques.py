"""Graphiques du tableau de bord (Altair).

Règles suivies :
  * une seule couleur quand il n'y a qu'une série ;
  * une échelle bleue (du clair au foncé) pour une intensité ;
  * une info-bulle au survol de chaque barre, point ou case ;
  * pas de double axe.
"""
from __future__ import annotations

import altair as alt
import pandas as pd

# Palette de référence (couleurs testées pour le daltonisme), dans l'ordre d'utilisation.
COULEUR_PRINCIPALE = "#257de0"     # bleu
COULEUR_SECONDAIRE = "#f47230"     # orange
# Échelle divergente : bleu (en dessous de la moyenne), gris (moyenne), rouge (au-dessus).
ECHELLE_DIVERGENTE = ["#1b64be", "#84b9f3", "#efefef", "#f39a9b", "#c62f30"]
# Format des grands nombres sur les axes : 800k, 1,2M.
FORMAT_COMPACT = "~s"


def barres_horizontales(donnees: pd.DataFrame, colonne_valeur: str, colonne_libelle: str, titre_valeur: str,
                        format_axe: str = FORMAT_COMPACT, format_info: str = ",.0f",
                        infos: list[str] | None = None) -> alt.Chart:
    """Barres horizontales triées, avec info-bulle."""
    info_bulle = ([alt.Tooltip(colonne_libelle, title="")]
                  + [alt.Tooltip(colonne_valeur, title=titre_valeur, format=format_info)]
                  + [alt.Tooltip(colonne) for colonne in (infos or [])])
    return alt.Chart(donnees).mark_bar(cornerRadiusEnd=4, color=COULEUR_PRINCIPALE, size=16).encode(
        x=alt.X(colonne_valeur, title=titre_valeur, axis=alt.Axis(format=format_axe, grid=True)),
        # Toutes les étiquettes affichées, sans les couper trop court.
        y=alt.Y(colonne_libelle, title=None, sort="-x", axis=alt.Axis(labelLimit=220, labelOverlap=False)),
        tooltip=info_bulle,
    ).properties(height=max(120, 26 * len(donnees)))


def courbe_mensuelle(donnees: pd.DataFrame, colonne_valeur: str, titre_valeur: str, couleur: str = COULEUR_PRINCIPALE,
                     format_valeur: str = ",.0f", format_axe: str = FORMAT_COMPACT) -> alt.Chart:
    """Courbe par mois, avec un point au survol."""
    base = alt.Chart(donnees).encode(
        x=alt.X("mois:O", title=None, axis=alt.Axis(labelAngle=-45)),
        y=alt.Y(f"{colonne_valeur}:Q", title=titre_valeur, axis=alt.Axis(format=format_axe)),
    )
    ligne = base.mark_line(color=couleur, strokeWidth=2)
    points = base.mark_circle(color=couleur, size=64).encode(
        tooltip=[alt.Tooltip("mois:O", title="Mois"), alt.Tooltip(f"{colonne_valeur}:Q", title=titre_valeur,
                                                                   format=format_valeur)])
    return (ligne + points).properties(height=280)


def carte_saisonnalite(donnees: pd.DataFrame) -> alt.Chart:
    """Catégories × mois : rouge = mois plus fort que la moyenne, bleu = plus faible, gris = moyen."""
    noms_mois = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
    donnees = donnees.assign(mois=donnees.numero_mois.map(lambda numero: noms_mois[numero - 1]))
    return alt.Chart(donnees).mark_rect(stroke="white", strokeWidth=2).encode(
        x=alt.X("mois:O", sort=noms_mois, title=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("categorie:N", title=None, axis=alt.Axis(labelLimit=220)),
        color=alt.Color("indice_saisonnier:Q", title="Indice",
                        scale=alt.Scale(range=ECHELLE_DIVERGENTE, domainMid=1.0)),
        tooltip=[alt.Tooltip("categorie:N", title="Catégorie"), alt.Tooltip("mois:O", title="Mois"),
                 alt.Tooltip("indice_saisonnier:Q", title="Indice (1 = mois moyen)", format=".2f")],
    ).properties(height=30 * donnees.categorie.nunique())


def barres_effet(donnees: pd.DataFrame, colonne_libelle: str) -> alt.Chart:
    """Hausse des ventes due à la mise en avant, en % (effet ×1,8 = +80 %). Les barres partent de zéro."""
    donnees = donnees.assign(hausse_des_ventes_pourcent=((donnees.effet_moyen - 1) * 100).round(0))
    return barres_horizontales(donnees, "hausse_des_ventes_pourcent", colonne_libelle, "Hausse des ventes (%)",
                               format_axe=".0f", format_info=".0f",
                               infos=["effet_moyen", "nombre_diffusions", "ventes_supplementaires"])
