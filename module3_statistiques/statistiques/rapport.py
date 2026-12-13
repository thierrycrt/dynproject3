"""Assemblage du rapport HTML et export des tableaux en CSV.

Le rapport est un seul fichier HTML, sans JavaScript ni ressource externe :
il s'ouvre hors ligne et peut être envoyé par e-mail au sponsor.
Tous les textes issus de la base sont échappés (html.escape) avant d'être insérés.
"""
from __future__ import annotations

import datetime as dt
import html
from pathlib import Path

import pandas as pd

from . import graphiques
from .indicateurs import Indicateurs

JOURS_EN_FRANCAIS = {"Monday": "lundi", "Tuesday": "mardi", "Wednesday": "mercredi", "Thursday": "jeudi",
                     "Friday": "vendredi", "Saturday": "samedi", "Sunday": "dimanche"}
CATEGORIES_SAISONNIERES = ["Solaire", "Rhume & hiver", "Allergies", "Anti-moustiques", "Minceur", "Soins visage"]

STYLE = """
body { font-family: Segoe UI, Arial, sans-serif; max-width: 1050px; margin: 24px auto; color: #1d3557; padding: 0 16px; }
h1 { border-bottom: 3px solid #2a6f97; padding-bottom: 6px; }
h2 { margin-top: 36px; color: #2a6f97; }
table { border-collapse: collapse; margin: 10px 0 18px; font-size: 13px; }
th, td { border: 1px solid #d0d7de; padding: 4px 8px; text-align: right; }
th { background: #edf6f9; }
td:first-child, th:first-child { text-align: left; }
.chiffres { display: flex; flex-wrap: wrap; gap: 12px; }
.chiffre { background: #edf6f9; border-radius: 8px; padding: 10px 16px; min-width: 150px; }
.chiffre b { display: block; font-size: 22px; }
.note { background: #fff4e6; border-left: 4px solid #e76f51; padding: 8px 12px; font-size: 14px; }
img { max-width: 100%; }
"""


def _nombre(valeur, decimales: int = 0) -> str:
    """Format français : espace pour les milliers, virgule pour les décimales."""
    texte = f"{valeur:,.{decimales}f}".replace(",", " ").replace(".", ",")
    return texte


def _tableau_html(tableau: pd.DataFrame, colonnes_pourcentage: tuple = (), colonnes_euros: tuple = ()) -> str:
    """Transforme un tableau pandas en tableau HTML lisible (pourcentages, euros, échappement)."""
    copie = tableau.copy()
    for colonne in copie.columns:
        if colonne in colonnes_pourcentage:
            copie[colonne] = copie[colonne].map(lambda valeur: _nombre(valeur * 100, 1) + " %")
        elif colonne in colonnes_euros:
            copie[colonne] = copie[colonne].map(lambda valeur: _nombre(valeur, 0) + " €")
        elif pd.api.types.is_float_dtype(copie[colonne]):
            copie[colonne] = copie[colonne].map(lambda valeur: _nombre(valeur, 2 if abs(valeur) < 100 else 0))
    entete = "".join(f"<th>{html.escape(str(colonne).replace('_', ' '))}</th>" for colonne in copie.columns)
    lignes = "".join("<tr>" + "".join(f"<td>{html.escape(str(valeur))}</td>" for valeur in ligne) + "</tr>"
                     for ligne in copie.itertuples(index=False))
    return f"<table><tr>{entete}</tr>{lignes}</table>"


def _image(image_base64: str, description: str) -> str:
    return f'<img alt="{html.escape(description)}" src="data:image/png;base64,{image_base64}">'


def construire_rapport(chemin_base: Path, dossier_sortie: Path, inclure_pharmacie_test: bool = False) -> Path:
    """Calcule tous les indicateurs, écrit les CSV dans tableaux/ et le rapport rapport_statistiques.html."""
    indicateurs = Indicateurs(chemin_base, inclure_pharmacie_test)
    try:
        tableaux = {
            "synthese": indicateurs.synthese(),
            "ca_mensuel": indicateurs.ca_mensuel(),
            "ventes_par_jour_de_semaine": indicateurs.ventes_par_jour_de_semaine(),
            "tickets_par_heure": indicateurs.tickets_par_heure(),
            "pharmacies": indicateurs.pharmacies(),
            "pharmacies_par_taille": indicateurs.pharmacies_par_taille(),
            "ca_par_categorie": indicateurs.ca_par_categorie(),
            "top_produits": indicateurs.top_produits(15),
            "classes_abc": indicateurs.classes_abc(),
            "resume_abc": indicateurs.resume_abc(),
            "saisonnalite_categories": indicateurs.saisonnalite_categories(),
            "stocks": indicateurs.stocks(),
            "demarque": indicateurs.demarque(),
            "fournisseurs": indicateurs.fournisseurs(),
            "produits_gratuits": indicateurs.produits_gratuits(),
            "diffusions": indicateurs.diffusions(),
            "ventes_pendant_et_hors_diffusion": indicateurs.ventes_pendant_et_hors_diffusion(),
        }
    finally:
        indicateurs.fermer()

    tableaux["ventes_par_jour_de_semaine"]["jour"] = tableaux["ventes_par_jour_de_semaine"]["jour"].map(JOURS_EN_FRANCAIS)

    # Export CSV (même format que le module 1 : séparateur ;, décimale ,).
    dossier_tableaux = dossier_sortie / "tableaux"
    dossier_tableaux.mkdir(parents=True, exist_ok=True)
    for nom, tableau in tableaux.items():
        tableau.to_csv(dossier_tableaux / f"{nom}.csv", sep=";", decimal=",", index=False, encoding="utf-8")

    synthese = tableaux["synthese"].iloc[0]
    diffusion = tableaux["ventes_pendant_et_hors_diffusion"].set_index("periode")["ventes_moyennes_par_jour"]
    rapport_naif = diffusion.get("Pendant une tête de gondole", float("nan")) / diffusion.get("Hors diffusion", float("nan"))
    gratuits = tableaux["produits_gratuits"]
    stocks = tableaux["stocks"]
    perimetre = "toutes les pharmacies, y compris la pharmacie test" if inclure_pharmacie_test \
        else "pharmacies du réseau (pharmacie test PH0000 exclue)"

    cartes = [
        ("Chiffre d'affaires TTC", _nombre(synthese.ca_ttc) + " €"),
        ("Tickets", _nombre(synthese.nb_tickets)),
        ("Panier moyen", _nombre(synthese.panier_moyen_ttc, 2) + " €"),
        ("Articles par ticket", _nombre(synthese.articles_par_ticket, 2)),
        ("Pharmacies", _nombre(synthese.nb_pharmacies)),
        ("Couverture de stock", _nombre(stocks.couverture_jours.mean(), 1) + " jours"),
    ]
    html_cartes = "".join(f'<div class="chiffre">{html.escape(titre)}<b>{html.escape(valeur)}</b></div>'
                          for titre, valeur in cartes)

    sections = [
        f"<h1>Statistiques descriptives — parapharmacie</h1>"
        f"<p>Période du {synthese.premier_jour:%d/%m/%Y} au {synthese.dernier_jour:%d/%m/%Y}, {html.escape(perimetre)}. "
        f"Rapport généré le {dt.date.today():%d/%m/%Y} à partir de la base DuckDB du module 2.</p>"
        f'<div class="chiffres">{html_cartes}</div>',

        "<h2>1. Ventes dans le temps</h2>"
        + _image(graphiques.courbe_ca_mensuel(tableaux["ca_mensuel"]), "CA mensuel")
        + _image(graphiques.barres_jour_de_semaine(tableaux["ventes_par_jour_de_semaine"]), "CA par jour")
        + _image(graphiques.barres_heures(tableaux["tickets_par_heure"]), "Tickets par heure"),

        "<h2>2. Pharmacies</h2>"
        + _image(graphiques.barres_pharmacies(tableaux["pharmacies"]), "CA par pharmacie")
        + _tableau_html(tableaux["pharmacies_par_taille"],
                        colonnes_euros=("ca_annuel_moyen_ttc", "ca_annuel_min_ttc", "ca_annuel_max_ttc")),

        "<h2>3. Produits</h2>"
        + _image(graphiques.barres_categories(tableaux["ca_par_categorie"]), "CA par catégorie")
        + _tableau_html(tableaux["ca_par_categorie"], colonnes_pourcentage=("part_ca",), colonnes_euros=("ca_ttc",))
        + "<h3>Classes ABC</h3>"
        + _image(graphiques.courbe_pareto(tableaux["classes_abc"]), "Pareto")
        + _tableau_html(tableaux["resume_abc"], colonnes_pourcentage=("part_produits", "part_ca"), colonnes_euros=("ca_ttc",))
        + "<h3>Top 15 des produits</h3>"
        + _tableau_html(tableaux["top_produits"], colonnes_euros=("ca_ttc",))
        + "<h3>Saisonnalité</h3>"
        + _image(graphiques.courbes_saisonnalite(tableaux["saisonnalite_categories"], CATEGORIES_SAISONNIERES), "Saisonnalité"),

        "<h2>4. Stocks</h2>"
        + _tableau_html(stocks, colonnes_pourcentage=("part_references_a_zero",), colonnes_euros=("stock_moyen_valeur_ht",))
        + "<h3>Démarque</h3>"
        + _tableau_html(tableaux["demarque"], colonnes_pourcentage=("part_des_ventes",)),

        "<h2>5. Achats et fournisseurs</h2>"
        + _image(graphiques.barres_taux_service(tableaux["fournisseurs"]), "Taux de service")
        + _tableau_html(tableaux["fournisseurs"][["raison_sociale", "type_fournisseur", "nb_lignes_recues", "taux_service",
                                                  "nb_manquants", "unites_gratuites", "part_gratuite", "delai_moyen_jours"]],
                        colonnes_pourcentage=("taux_service", "part_gratuite"))
        + "<h3>Produits gratuits reçus</h3>"
        + _tableau_html(gratuits, colonnes_euros=("valeur_achat_ht",)),

        "<h2>6. Têtes de gondole et vitrines</h2>"
        + _tableau_html(tableaux["diffusions"], colonnes_pourcentage=("part_campagnes_nationales",))
        + _image(graphiques.barres_diffusion(tableaux["ventes_pendant_et_hors_diffusion"]), "Ventes et diffusions")
        + _tableau_html(tableaux["ventes_pendant_et_hors_diffusion"])
        + f'<p class="note">En comparaison brute, un produit vend {_nombre(rapport_naif, 1)} fois plus quand il est en '
          "tête de gondole. Ce chiffre <b>surestime</b> l'effet réel : on choisit pour la TG des produits déjà "
          "populaires et de saison. L'effet causal sera mesuré par l'analyse contrefactuelle du module 4.</p>",
    ]
    document = ("<!DOCTYPE html><html lang='fr'><head><meta charset='utf-8'>"
                f"<title>Statistiques parapharmacie</title><style>{STYLE}</style></head><body>"
                + "".join(sections) + "</body></html>")
    chemin_rapport = dossier_sortie / "rapport_statistiques.html"
    chemin_rapport.write_text(document, encoding="utf-8")
    return chemin_rapport
