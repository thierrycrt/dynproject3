"""Rapport qualité HTML : ce qui a été reçu, accepté, corrigé, mis en quarantaine, et pourquoi.

Un seul fichier HTML, sans JavaScript ni ressource externe. Les textes venant de la base sont échappés.
"""
from __future__ import annotations

import datetime as dt
import html
from pathlib import Path

import duckdb
import pandas as pd

STYLE = """
body { font-family: Segoe UI, Arial, sans-serif; max-width: 1050px; margin: 24px auto; color: #1d3557; padding: 0 16px; }
h1 { border-bottom: 3px solid #2a6f97; padding-bottom: 6px; }
h2 { margin-top: 32px; color: #2a6f97; }
table { border-collapse: collapse; margin: 10px 0 18px; font-size: 13px; }
th, td { border: 1px solid #d0d7de; padding: 4px 8px; text-align: right; vertical-align: top; }
th { background: #edf6f9; }
td:first-child, th:first-child { text-align: left; }
td.texte { text-align: left; font-family: Consolas, monospace; font-size: 12px; }
td.gauche { text-align: left; }
.phrase { font-size: 20px; background: #edf6f9; border-radius: 8px; padding: 12px 16px; }
.barre { background: #2a6f97; height: 12px; display: inline-block; vertical-align: middle; }
"""


def _nombre(valeur, decimales: int = 0) -> str:
    return f"{valeur:,.{decimales}f}".replace(",", " ").replace(".", ",")


def _tableau(tableau: pd.DataFrame, colonnes_pourcentage=(), colonnes_texte=(), colonne_barre=None) -> str:
    entete = "".join(f"<th>{html.escape(colonne.replace('_', ' '))}</th>" for colonne in tableau.columns)
    if colonne_barre:
        entete += "<th></th>"
    lignes = []
    for ligne in tableau.itertuples(index=False):
        cellules = []
        for colonne, valeur in zip(tableau.columns, ligne):
            if colonne in colonnes_pourcentage:
                texte, classe = _nombre(float(valeur) * 100, 2) + " %", ""
            elif colonne in colonnes_texte:
                texte, classe = str(valeur), ' class="texte"'
            elif isinstance(valeur, (int, float)) and not isinstance(valeur, bool):
                texte, classe = _nombre(valeur), ""
            else:
                texte, classe = str(valeur), ' class="gauche"'
            cellules.append(f"<td{classe}>{html.escape(texte)}</td>")
        if colonne_barre:
            largeur = max(1, int(float(getattr(ligne, colonne_barre)) * 300))
            cellules.append(f'<td><span class="barre" style="width:{largeur}px"></span></td>')
        lignes.append("<tr>" + "".join(cellules) + "</tr>")
    return f"<table><tr>{entete}</tr>{''.join(lignes)}</table>"


def ecrire_rapport_qualite(chemin_base: Path, chemin_rapport: Path) -> Path:
    connexion = duckdb.connect(str(chemin_base), read_only=True)
    try:
        resume = connexion.execute("SELECT * FROM v_qualite_resume").df().iloc[0]
        familles = connexion.execute("SELECT * FROM v_qualite_familles").df()
        regles = connexion.execute("SELECT * FROM v_qualite_regles").df()
        tables = connexion.execute("SELECT * FROM v_qualite_tables").df()
        exemples = connexion.execute("""
            SELECT code_regle, table_source, fichier, ligne, left(contenu_brut, 110) AS contenu_brut
            FROM (SELECT *, row_number() OVER (PARTITION BY code_regle ORDER BY fichier, ligne) AS rang
                  FROM quarantaine WHERE table_source NOT LIKE 'verite.%')
            WHERE rang <= 2 ORDER BY code_regle, rang""").df()
        corrections = connexion.execute("""
            SELECT type_correction, table_source, colonne, count(*) AS nb,
                   any_value(valeur_brute) AS exemple_avant, any_value(valeur_corrigee) AS exemple_apres
            FROM journal_corrections GROUP BY ALL ORDER BY nb DESC""").df()
        sources = connexion.execute("SELECT count(*) AS nb, sum(taille_octets) AS octets FROM sources").df().iloc[0]
    finally:
        connexion.close()

    sections = [
        "<h1>Rapport qualité — extraction et contrôle</h1>",
        f'<p class="phrase">{html.escape(resume.phrase)}</p>',
        f"<p>{_nombre(sources.nb)} fichiers sources ({_nombre(sources.octets / 1e6, 1)} Mo), copiés sans modification "
        "dans la base (schéma <code>brut</code>, empreinte SHA-256 de chaque fichier). "
        "Aucune ligne n'est supprimée : chaque ligne refusée est conservée dans la table <code>quarantaine</code> "
        f"avec la raison du refus. Rapport généré le {dt.date.today():%d/%m/%Y}.</p>",
        "<h2>Rejets par famille</h2>",
        _tableau(familles, colonnes_pourcentage=("part_des_rejets",), colonne_barre="part_des_rejets"),
        "<h2>Rejets par règle</h2>",
        _tableau(regles, colonnes_pourcentage=("part_des_rejets",), colonne_barre="part_des_rejets"),
        "<h2>Par table</h2>",
        _tableau(tables, colonnes_pourcentage=("taux_rejet",)),
        "<h2>Corrections sans rejet</h2>",
        "<p>Ces valeurs étaient justes mais mal écrites (espaces, accents, majuscules, variantes). "
        "Elles sont corrigées et chaque correction est notée dans <code>journal_corrections</code>.</p>",
        _tableau(corrections, colonnes_texte=("exemple_avant", "exemple_apres")),
        "<h2>Exemples de lignes en quarantaine</h2>",
        _tableau(exemples, colonnes_texte=("contenu_brut",)),
        "<h2>Faux positifs évités</h2>",
        "<ul><li>Une vente à 0 € (produit offert) est acceptée si quantité × prix − remise = 0.</li>"
        "<li>Une réception sans quantité facturée mais avec des unités gratuites (dotation) est acceptée.</li>"
        "<li>Une réception à 0 avec le motif « rupture fournisseur » est un manquant normal.</li>"
        "<li>Une date de livraison prévue dans le futur est normale (commande en cours).</li></ul>",
    ]
    document = ("<!DOCTYPE html><html lang='fr'><head><meta charset='utf-8'><title>Rapport qualité</title>"
                f"<style>{STYLE}</style></head><body>{''.join(sections)}</body></html>")
    chemin_rapport.parent.mkdir(parents=True, exist_ok=True)
    chemin_rapport.write_text(document, encoding="utf-8")
    return chemin_rapport
