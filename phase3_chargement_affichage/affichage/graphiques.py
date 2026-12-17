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


# ---------------------------------------------------------------------------------- analyses reprises de la V2
# Couleurs de la V2 : semaines mises en avant en bleu foncé, autres semaines en bleu clair, référence en tirets.
COULEUR_MISE_EN_AVANT = "#2453c4"
COULEUR_HORS_MISE_EN_AVANT = "#cad7f1"
COULEUR_BANDE = "#fdeedd"
COULEUR_REFERENCE = "#a8442a"
COULEUR_REFERENCE_GRISE = "#dde1e7"
COULEUR_AUTRES = "#9aa1ab"     # produits ou emplacements au-delà des 8 couleurs
# Palette catégorielle (8 couleurs dans un ordre fixe), testée pour le daltonisme.
PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
# Niveaux de risque de rupture (couleurs de la tuile de la V2).
COULEURS_RISQUE = {"probable": "#d9534f", "à surveiller": "#f0a33a", "faible": "#3fb6a8"}
UN_JOUR = pd.Timedelta(days=1)


def ventes_par_semaine(semaines: pd.DataFrame, bandes: pd.DataFrame) -> alt.Chart:
    """Ventes de chaque semaine : bleu foncé pendant la mise en avant, bandes orange, référence en tirets.

    semaines : semaine, quantite_vendue, statut, reference, rupture, ventes_perdues (calculs.fiche_produit).
    """
    semaines = semaines.assign(
        semaine=pd.to_datetime(semaines.semaine),
        fin_barre=pd.to_datetime(semaines.semaine) + 5 * UN_JOUR,      # 2 jours de vide entre deux barres
        periode=semaines.statut.map(lambda statut: "Semaine mise en avant" if statut == "diffusee" else "Hors mise en avant"),
    )
    axe_x = alt.X("semaine:T", title=None, axis=alt.Axis(format="%b %y", labelAngle=0, tickCount="month"))
    info_bulle = [alt.Tooltip("semaine:T", title="Semaine du", format="%d/%m/%Y"),
                  alt.Tooltip("quantite_vendue:Q", title="Unités vendues"),
                  alt.Tooltip("reference:Q", title="Référence sans mise en avant", format=".1f"),
                  alt.Tooltip("periode:N", title="Période"), alt.Tooltip("ventes_perdues:Q", title="Ventes perdues (rupture)")]
    barres = alt.Chart(semaines).mark_bar(cornerRadiusTopLeft=2, cornerRadiusTopRight=2).encode(
        # Barre posée sur zéro (y2) : avec un début et une fin de semaine, la hauteur doit être donnée en entier.
        x=axe_x, x2="fin_barre:T",
        y=alt.Y("quantite_vendue:Q", title="Unités vendues"), y2=alt.datum(0),
        color=alt.Color("periode:N", title=None, legend=alt.Legend(orient="top"),
                        scale=alt.Scale(domain=["Semaine mise en avant", "Hors mise en avant"],
                                        range=[COULEUR_MISE_EN_AVANT, COULEUR_HORS_MISE_EN_AVANT])),
        tooltip=info_bulle)
    reference = alt.Chart(semaines.dropna(subset=["reference"])).mark_rule(
        color=COULEUR_REFERENCE, strokeWidth=2, strokeDash=[3, 3]).encode(x=axe_x, x2="fin_barre:T", y="reference:Q",
                                                                            tooltip=info_bulle)
    couches = [barres, reference]
    if not bandes.empty:
        bandes = bandes.assign(debut=pd.to_datetime(bandes.debut) - UN_JOUR, fin=pd.to_datetime(bandes.fin) + 6 * UN_JOUR,
                               etiquette=bandes.ecart_pourcent.map(lambda ecart: "" if pd.isna(ecart) else f"{ecart:+.0f} %"))
        fond = alt.Chart(bandes).mark_rect(color=COULEUR_BANDE, stroke="#e8913f", strokeOpacity=0.5).encode(
            x="debut:T", x2="fin:T",
            tooltip=[alt.Tooltip("debut:T", title="Mise en avant du", format="%d/%m/%Y"),
                     alt.Tooltip("etiquette:N", title="Écart à la référence")])
        etiquettes = alt.Chart(bandes).mark_text(dy=-6, fontWeight="bold", color="#b4541a").encode(
            x=alt.X("milieu:T"), y=alt.value(8), text="etiquette:N").transform_calculate(
            milieu="(toDate(datum.debut) + toDate(datum.fin)) / 2")
        couches = [fond, *couches, etiquettes]
    return alt.layer(*couches).properties(height=340)


def ventes_par_mois_avec_et_sans(mois: pd.DataFrame) -> alt.Chart:
    """Unités par mois : semaines mises en avant (bleu foncé) empilées sur les autres semaines (bleu clair)."""
    mois = mois.assign(libelle=mois.mois + mois.partiel.map(lambda partiel: "*" if partiel else ""))
    longues = pd.concat([
        mois.assign(periode="Semaines sans mise en avant", unites=mois.quantite_totale - mois.quantite_avec_diffusion, ordre=0),
        mois.assign(periode="Semaines mises en avant", unites=mois.quantite_avec_diffusion, ordre=1)])
    return alt.Chart(longues).mark_bar().encode(
        x=alt.X("libelle:O", title=None, sort=list(mois.libelle), axis=alt.Axis(labelAngle=-45)),
        y=alt.Y("unites:Q", title="Unités vendues", stack="zero"),
        color=alt.Color("periode:N", title=None, legend=alt.Legend(orient="top"),
                        scale=alt.Scale(domain=["Semaines sans mise en avant", "Semaines mises en avant"],
                                        range=[COULEUR_HORS_MISE_EN_AVANT, COULEUR_MISE_EN_AVANT])),
        order="ordre:Q",
        tooltip=[alt.Tooltip("mois:O", title="Mois"), alt.Tooltip("periode:N", title="Période"),
                 alt.Tooltip("unites:Q", title="Unités"), alt.Tooltip("montant_ttc:Q", title="CA TTC du mois", format=",.0f")],
    ).properties(height=300)


def vendu_et_reference_par_produit(par_produit: pd.DataFrame, couleurs: dict[str, str]) -> alt.Chart:
    """Pour chaque produit passé sur l'emplacement : unités vendues (couleur du produit) et référence (gris)."""
    longues = pd.concat([
        par_produit.assign(serie="Vendu sur l'emplacement", unites=par_produit.quantite_vendue,
                           couleur=par_produit.code_produit.map(couleurs)),
        par_produit.assign(serie="Référence sans mise en avant", unites=par_produit.reference, couleur=COULEUR_REFERENCE_GRISE)])
    return alt.Chart(longues).mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
        x=alt.X("code_produit:N", title=None, sort=list(par_produit.code_produit), axis=alt.Axis(labelAngle=-45)),
        xOffset=alt.XOffset("serie:N", sort=["Vendu sur l'emplacement", "Référence sans mise en avant"]),
        y=alt.Y("unites:Q", title="Unités"),
        color=alt.Color("couleur:N", scale=None),
        tooltip=[alt.Tooltip("libelle:N", title="Produit"), alt.Tooltip("serie:N", title=""),
                 alt.Tooltip("unites:Q", title="Unités", format=",.1f"),
                 alt.Tooltip("ecart_reference_pourcent:Q", title="Écart corrigé (%)"),
                 alt.Tooltip("nombre_semaines:Q", title="Semaines sur l'emplacement")],
    ).properties(height=320)


def occupation_par_semaine(lignes: pd.DataFrame, references: pd.DataFrame, couleurs: dict[str, str]) -> alt.Chart:
    """Unités vendues par les produits présents sur l'emplacement, empilées semaine par semaine.

    lignes : semaine, code_produit, libelle, quantite_vendue, rupture ; references : semaine, reference.
    """
    lignes = lignes.assign(semaine=pd.to_datetime(lignes.semaine), fin_barre=pd.to_datetime(lignes.semaine) + 5 * UN_JOUR,
                           couleur=lignes.code_produit.map(couleurs).fillna(COULEUR_AUTRES))
    # Empilement calculé ici : haut = cumul des produits de la semaine, bas = haut − ventes du produit.
    lignes["haut"] = lignes.groupby("semaine").quantite_vendue.cumsum()
    lignes["bas"] = lignes.haut - lignes.quantite_vendue
    axe_x = alt.X("semaine:T", title=None, axis=alt.Axis(format="%b %y", labelAngle=0, tickCount="month"))
    barres = alt.Chart(lignes).mark_bar(stroke="white", strokeWidth=1).encode(
        x=axe_x, x2="fin_barre:T", y=alt.Y("haut:Q", title="Unités vendues"), y2="bas:Q",
        color=alt.Color("couleur:N", scale=None),
        tooltip=[alt.Tooltip("semaine:T", title="Semaine du", format="%d/%m/%Y"), alt.Tooltip("libelle:N", title="Produit"),
                 alt.Tooltip("quantite_vendue:Q", title="Unités"), alt.Tooltip("rupture:N", title="Rupture")])
    references = references.dropna(subset=["reference"]).assign(
        semaine=lambda tableau: pd.to_datetime(tableau.semaine), fin_barre=lambda tableau: tableau.semaine + 5 * UN_JOUR)
    reference = alt.Chart(references).mark_rule(color=COULEUR_REFERENCE, strokeWidth=2, strokeDash=[3, 3]).encode(
        x=axe_x, x2="fin_barre:T", y="reference:Q",
        tooltip=[alt.Tooltip("semaine:T", title="Semaine du", format="%d/%m/%Y"),
                 alt.Tooltip("reference:Q", title="Référence sans mise en avant", format=".1f")])
    return alt.layer(barres, reference).properties(height=320)


def ca_additionnel_par_mois(mensuel: pd.DataFrame, couleurs: dict[str, str]) -> alt.Chart:
    """CA additionnel de chaque mois, empilé par emplacement (les gains négatifs passent sous zéro).

    mensuel : mois, partiel, code_emplacement, montant_additionnel.
    """
    ordre = list(couleurs) + ["Autres emplacements"]
    mensuel = mensuel.assign(
        serie=mensuel.code_emplacement.map(lambda code: code if code in couleurs else "Autres emplacements"),
        libelle=mensuel.mois + mensuel.partiel.map(lambda partiel: "*" if partiel else ""))
    presentes = [serie for serie in ordre if serie in set(mensuel.serie)]
    return alt.Chart(mensuel).mark_bar().encode(
        x=alt.X("libelle:O", title=None, sort=list(dict.fromkeys(mensuel.libelle)), axis=alt.Axis(labelAngle=-45)),
        y=alt.Y("sum(montant_additionnel):Q", title="CA additionnel (€)", stack="zero"),
        color=alt.Color("serie:N", title=None, legend=alt.Legend(orient="top"),
                        scale=alt.Scale(domain=presentes,
                                        range=[couleurs.get(serie, COULEUR_AUTRES) for serie in presentes])),
        tooltip=[alt.Tooltip("mois:O", title="Mois"), alt.Tooltip("serie:N", title="Emplacement"),
                 alt.Tooltip("sum(montant_additionnel):Q", title="CA additionnel (€)", format=",.0f")],
    ).properties(height=320)


def couverture_des_produits_a_risque(produits: pd.DataFrame, horizon: int) -> alt.Chart:
    """Jours de stock restants des produits les plus à risque, couleur = niveau de risque à l'horizon choisi."""
    # Le plus risqué en haut : on trie sur le rang dans la liste reçue.
    produits = produits.assign(rang=range(len(produits)), produit=produits.code_produit + " · " + produits.libelle)
    return alt.Chart(produits).mark_bar(cornerRadiusEnd=4).encode(
        x=alt.X("couverture_jours:Q", title="Jours de stock restants"),
        y=alt.Y("produit:N", title=None, sort=alt.EncodingSortField("rang", order="ascending"),
                axis=alt.Axis(labelLimit=320)),
        # Légende à droite : en haut, elle prendrait la hauteur des barres dans Streamlit.
        color=alt.Color(f"risque_{horizon}j:N", title=f"Risque à {horizon} jours",
                        scale=alt.Scale(domain=list(COULEURS_RISQUE), range=list(COULEURS_RISQUE.values()))),
        tooltip=[alt.Tooltip("code_produit:N", title="Code"), alt.Tooltip("libelle:N", title="Produit"),
                 alt.Tooltip("couverture_jours:Q", title="Couverture (jours)", format=".1f"),
                 alt.Tooltip(f"proba_rupture_{horizon}j:Q", title=f"Probabilité à {horizon} j", format=".0%"),
                 alt.Tooltip("stock_actuel:Q", title="Stock"), alt.Tooltip("en_cours_fournisseur:Q", title="En-cours")],
    ).properties(height=alt.Step(30))     # 30 px par produit


def demande_passee_et_prevue(semaines: pd.DataFrame) -> alt.Chart:
    """Demande des dernières semaines (bleu clair) puis des 4 semaines prévues (bleu foncé).

    semaines : semaine, libelle (« 06/10 » ou « S+1 »), demande, periode (« Demande passée » ou « Demande prévue »).
    """
    barres = alt.Chart(semaines).mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
        x=alt.X("libelle:O", title=None, sort=list(semaines.libelle), axis=alt.Axis(labelAngle=0)),
        y=alt.Y("demande:Q", title="Demande (unités)"),
        color=alt.Color("periode:N", title=None, legend=alt.Legend(orient="top"),
                        scale=alt.Scale(domain=["Demande passée", "Demande prévue"], range=["#9fb6e6", COULEUR_MISE_EN_AVANT])),
        tooltip=[alt.Tooltip("semaine:T", title="Semaine du", format="%d/%m/%Y"), alt.Tooltip("periode:N", title=""),
                 alt.Tooltip("demande:Q", title="Unités", format=",.1f")])
    valeurs = barres.mark_text(dy=-6, fontSize=10, color="#6b7280").encode(
        text=alt.Text("demande:Q", format=",.0f"), color=alt.value("#6b7280"))
    return alt.layer(barres, valeurs).properties(height=320)
