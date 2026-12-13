"""Graphiques du rapport, dessinés avec matplotlib.

Chaque fonction reçoit un tableau pandas et renvoie l'image PNG en texte base64.
L'image est ensuite intégrée directement dans le HTML : le rapport fonctionne hors ligne.
"""
from __future__ import annotations

import base64
import io

import matplotlib

matplotlib.use("Agg")  # dessin sans écran (serveur, tests, Windows sans affichage)
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

COULEUR_PRINCIPALE = "#2a6f97"
COULEUR_SECONDAIRE = "#a9d6e5"
COULEUR_ALERTE = "#e76f51"
NOMS_DES_MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]


def _en_base64(figure) -> str:
    """Convertit une figure matplotlib en image PNG encodée en base64."""
    tampon = io.BytesIO()
    figure.savefig(tampon, format="png", dpi=110, bbox_inches="tight")
    plt.close(figure)
    return base64.b64encode(tampon.getvalue()).decode("ascii")


def _nouvelle_figure(largeur: float = 8, hauteur: float = 3.6):
    figure, axe = plt.subplots(figsize=(largeur, hauteur))
    axe.spines[["top", "right"]].set_visible(False)
    axe.grid(axis="y", alpha=0.3)
    return figure, axe


def _format_euros(valeur, _position=None) -> str:
    if abs(valeur) >= 1_000_000:
        return f"{valeur / 1_000_000:.1f} M€".replace(".", ",")
    if abs(valeur) >= 10_000:
        return f"{valeur / 1_000:.0f} k€"
    if abs(valeur) >= 1_000:
        return f"{valeur / 1_000:.1f} k€".replace(".", ",")
    return f"{valeur:.0f} €"


def courbe_ca_mensuel(tableau: pd.DataFrame) -> str:
    figure, axe = _nouvelle_figure()
    axe.plot(tableau["mois"], tableau["ca_ttc"], color=COULEUR_PRINCIPALE, marker="o", linewidth=2)
    axe.yaxis.set_major_formatter(_format_euros)
    axe.set_ylim(bottom=0)
    axe.set_title("Chiffre d'affaires TTC du réseau par mois")
    return _en_base64(figure)


def barres_jour_de_semaine(tableau: pd.DataFrame) -> str:
    figure, axe = _nouvelle_figure(6, 3.2)
    axe.bar(tableau["jour"], tableau["ca_moyen_par_pharmacie"], color=COULEUR_PRINCIPALE)
    axe.yaxis.set_major_formatter(_format_euros)
    axe.set_title("CA moyen d'une pharmacie selon le jour")
    return _en_base64(figure)


def barres_heures(tableau: pd.DataFrame) -> str:
    figure, axe = _nouvelle_figure(6, 3.2)
    axe.bar(tableau["heure"].astype(str) + "h", tableau["part_tickets"] * 100, color=COULEUR_SECONDAIRE,
            edgecolor=COULEUR_PRINCIPALE)
    axe.set_ylabel("% des tickets")
    axe.set_title("Passages en caisse selon l'heure")
    return _en_base64(figure)


def barres_pharmacies(tableau: pd.DataFrame) -> str:
    couleurs_par_taille = {"petite": COULEUR_SECONDAIRE, "moyenne": COULEUR_PRINCIPALE, "grande": "#014f86"}
    figure, axe = _nouvelle_figure(9, 3.8)
    axe.bar(tableau["code_pharmacie"], tableau["ca_annuel_ttc"],
            color=[couleurs_par_taille.get(taille, "grey") for taille in tableau["taille"]])
    axe.yaxis.set_major_formatter(_format_euros)
    axe.tick_params(axis="x", rotation=60)
    # Légende construite à la main : une pastille de couleur par taille.
    pastilles = [Patch(color=couleur, label=taille) for taille, couleur in couleurs_par_taille.items()]
    axe.legend(handles=pastilles, title="Taille", frameon=False)
    axe.set_title("CA parapharmacie annuel par pharmacie")
    return _en_base64(figure)


def barres_categories(tableau: pd.DataFrame) -> str:
    tableau_trie = tableau.sort_values("ca_ttc")
    figure, axe = _nouvelle_figure(8, 4.5)
    axe.barh(tableau_trie["categorie"], tableau_trie["ca_ttc"], color=COULEUR_PRINCIPALE)
    axe.xaxis.set_major_formatter(_format_euros)
    axe.grid(axis="y", alpha=0)
    axe.grid(axis="x", alpha=0.3)
    axe.set_title("CA TTC par catégorie")
    return _en_base64(figure)


def courbe_pareto(produits_abc: pd.DataFrame) -> str:
    figure, axe = _nouvelle_figure(7, 3.6)
    part_des_produits = produits_abc["rang"] / len(produits_abc) * 100
    axe.plot(part_des_produits, produits_abc["part_cumulee"] * 100, color=COULEUR_PRINCIPALE, linewidth=2)
    for seuil in (80, 95):
        axe.axhline(seuil, color=COULEUR_ALERTE, linestyle="--", linewidth=1)
    axe.set_xlabel("% des produits (du plus vendu au moins vendu)")
    axe.set_ylabel("% cumulé du CA")
    axe.set_title("Courbe de Pareto (classes A / B / C)")
    return _en_base64(figure)


def courbes_saisonnalite(tableau: pd.DataFrame, categories: list[str]) -> str:
    figure, axe = _nouvelle_figure(8, 3.8)
    for categorie in categories:
        lignes = tableau[tableau["categorie"] == categorie]
        axe.plot(lignes["mois"], lignes["indice_saisonnier"], marker="o", label=categorie)
    axe.axhline(1, color="grey", linewidth=1)
    axe.set_xticks(range(1, 13), NOMS_DES_MOIS)
    axe.set_ylabel("indice (1 = mois moyen)")
    axe.legend(frameon=False, fontsize=8, ncol=2)
    axe.set_title("Saisonnalité des ventes par catégorie")
    return _en_base64(figure)


def barres_taux_service(tableau: pd.DataFrame) -> str:
    tableau_trie = tableau.sort_values("taux_service")
    figure, axe = _nouvelle_figure(8, 4.5)
    couleurs = [COULEUR_ALERTE if taux < 0.95 else COULEUR_PRINCIPALE for taux in tableau_trie["taux_service"]]
    axe.barh(tableau_trie["raison_sociale"], tableau_trie["taux_service"] * 100, color=couleurs)
    axe.set_xlim(80, 100)
    axe.grid(axis="y", alpha=0)
    axe.grid(axis="x", alpha=0.3)
    axe.set_xlabel("% des quantités commandées réellement livrées")
    axe.set_title("Taux de service des fournisseurs (rouge : moins de 95 %)")
    return _en_base64(figure)


def barres_diffusion(tableau: pd.DataFrame) -> str:
    figure, axe = _nouvelle_figure(6, 3.2)
    # Retour à la ligne dans les libellés pour éviter qu'ils se chevauchent.
    libelles = tableau["periode"].str.replace("Pendant une ", "Pendant une\n", regex=False)
    axe.bar(libelles, tableau["ventes_moyennes_par_jour"],
            color=[COULEUR_SECONDAIRE, COULEUR_PRINCIPALE, COULEUR_ALERTE][:len(tableau)])
    axe.set_ylabel("unités vendues / jour")
    axe.set_title("Produits diffusés : ventes moyennes par jour")
    return _en_base64(figure)
