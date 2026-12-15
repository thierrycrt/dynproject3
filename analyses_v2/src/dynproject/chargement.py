"""Lecture et écriture des tables, et objet Etoile : la vue d'UNE pharmacie gardée en mémoire.

Adaptation V3 : les tables ne viennent plus de la base SQLite de la V2.
Elles sont lues dans l'entrepôt de la phase 2 et dans les tables propres de la phase 1
(module adaptation_v3), puis présentées avec les colonnes de la V2.

Les analyses (produit, emplacement, parc, rupture, prévision) travaillent toujours sur une seule pharmacie :
charger_etoile("PH0002") lit les lignes de PH0002 et les présente avec les colonnes habituelles
(fait_ventes_stock, dim_produit avec le prix de la pharmacie, ses têtes de gondole, ses commandes...).
"""
import argparse
import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from . import adaptation_v3, config

# Colonnes de dates de chaque table (converties en Timestamp)
COLONNES_DATES = {
    "dim_tarif": ["date_debut", "date_fin"],
    "fait_commandes": ["date_commande", "semaine_commande", "date_livraison_prevue"],
    "fait_receptions": ["date_reception", "semaine_reception"],
    "fait_diffusions": ["date_debut", "date_fin"],
    "fait_ventes_stock": ["semaine"],
}

# Les tables dont a besoin une Etoile (une pharmacie)
TABLES_ETOILE = ["dim_pharmacie", "dim_produit", "dim_assortiment", "dim_tarif", "dim_emplacement",
                 "fait_ventes_stock", "fait_diffusions", "fait_commandes", "fait_receptions"]


def lister_pharmacies(dossier_entrepot: Path = config.DOSSIER_ENTREPOT) -> list:
    """Les codes des pharmacies présentes dans l'entrepôt V3 (PH0000, PH0001...)."""
    return list(adaptation_v3.lister_pharmacies(dossier_entrepot)["code_pharmacie"])


def _en_texte(t: pd.DataFrame) -> pd.DataFrame:
    """Dates -> texte AAAA-MM-JJ (date_heure : AAAA-MM-JJ hh:mm:ss), comme dans les CSV."""
    t = t.copy()
    for c in t.columns:
        if pd.api.types.is_datetime64_any_dtype(t[c]):
            t[c] = t[c].dt.strftime("%Y-%m-%d %H:%M:%S" if c == "date_heure" else "%Y-%m-%d")
    return t


def ecrire_csv(df: pd.DataFrame, chemin: Path) -> Path:
    """Écrit un CSV au format français (UTF-8, dates AAAA-MM-JJ)."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    _en_texte(df).to_csv(chemin, sep=config.CSV_SEP, decimal=config.CSV_DECIMAL, index=False)
    return chemin


def _nom_de_fichier(texte: str) -> str:
    """« Pharmacie du Centre » -> « Pharmacie_du_Centre » ; tout caractère hors lettres, chiffres, - et _ devient _."""
    return re.sub(r"[^\w-]+", "_", texte).strip("_") or "sans_nom"


@dataclass
class Etoile:
    """Les tables d'UNE pharmacie utiles aux analyses, dates converties.

    ventes       fait_ventes_stock : 1 ligne = 1 produit x 1 semaine (produits de l'assortiment)
    diffusions   fait_diffusions   : 1 ligne = 1 diffusion (un produit, une tête de gondole, n semaines)
    produits     dim_produit       : 1 ligne = 1 produit de l'assortiment, avec le prix actuel de la pharmacie
    emplacements dim_emplacement   : 1 ligne = 1 tête de gondole de la pharmacie
    commandes    fait_commandes    : 1 ligne = 1 produit commandé (num_commande = n° de ligne de commande)
    receptions   fait_receptions   : 1 ligne = 1 ligne de commande reçue
    pharmacie / nom_pharmacie : « PH01 » / « Pharmacie du Centre »
    """
    ventes: pd.DataFrame
    diffusions: pd.DataFrame
    produits: pd.DataFrame
    emplacements: pd.DataFrame
    commandes: pd.DataFrame = None
    receptions: pd.DataFrame = None
    pharmacie: str = ""
    nom_pharmacie: str = ""
    _par_produit: dict = field(default=None, init=False, repr=False)
    _cache: dict = field(default_factory=dict, init=False, repr=False)

    @property
    def libelle(self) -> str:
        """« PH01 · Pharmacie du Centre » : affiché dans les pages."""
        return f"{self.pharmacie} · {self.nom_pharmacie}" if self.pharmacie else ""

    @property
    def suffixe(self) -> str:
        """« PH01_Pharmacie_du_Centre » : ajouté au nom de chaque fichier produit pour la pharmacie."""
        # Seuls lettres, chiffres, - et _ sont gardés : un nom contenant / ou .. ne peut pas faire écrire ailleurs
        return f"{self.pharmacie}_{_nom_de_fichier(self.nom_pharmacie)}" if self.pharmacie else "sans_pharmacie"

    def historique(self, code_produit: str) -> pd.DataFrame:
        """Toutes les semaines d'un produit, indexées par semaine.

        Le découpage par produit est fait une seule fois (groupby) puis gardé en mémoire :
        les pages appellent cette méthode des centaines de fois.
        """
        if self._par_produit is None:
            self._par_produit = {c: g.set_index("semaine").sort_index()
                                 for c, g in self.ventes.groupby("code_produit")}
        if code_produit not in self._par_produit:
            raise KeyError(f"Produit inconnu dans {self.libelle or 'la pharmacie'} : {code_produit}")
        return self._par_produit[code_produit]

    def memo(self, cle: tuple, calcul):
        """Mémoïsation : calcule une seule fois un résultat intermédiaire et le garde en mémoire.

        Les pages redemandent souvent la même chose (la série d'un produit diffusé sur deux écrans,
        les diffusions d'un produit pour chaque période...) : on ne refait pas le calcul.
        Les tables de l'Etoile ne doivent pas être modifiées après le chargement.
        """
        if cle not in self._cache:
            self._cache[cle] = calcul()
        return self._cache[cle]

    def diffusions_produit(self, code_produit: str) -> pd.DataFrame:
        """Les lignes de fait_diffusions d'un produit (découpage fait une seule fois)."""
        par_produit = self.memo(("diffusions_par_produit",),
                                lambda: {c: g for c, g in self.diffusions.groupby("code_produit")})
        return par_produit.get(code_produit, self.diffusions.iloc[0:0])

    def produit(self, code_produit: str) -> pd.Series:
        """La ligne de dim_produit d'un produit (libellé, catégorie, prix...)."""
        ligne = self.produits[self.produits["code_produit"] == code_produit]
        if ligne.empty:
            raise KeyError(f"Produit inconnu dans {self.libelle or 'la pharmacie'} : {code_produit}")
        return ligne.iloc[0]

    def produit_le_plus_diffuse(self) -> str:
        """Le produit qui a eu le plus de diffusions (fiche produit par défaut)."""
        if self.diffusions.empty:
            return self.produits["code_produit"].iloc[0]
        return self.diffusions["code_produit"].value_counts().sort_index().idxmax()


def convertir_dates(nom: str, t: pd.DataFrame) -> pd.DataFrame:
    """Convertit en dates les colonnes de dates d'une table (texte AAAA-MM-JJ -> Timestamp)."""
    t = t.copy()
    for c in COLONNES_DATES.get(nom, []):
        if c in t:
            t[c] = pd.to_datetime(t[c])
    return t


def etoile_depuis_tables(tables: dict, pharmacie: str = config.PHARMACIE_DEFAUT) -> Etoile:
    """Construit la vue d'une pharmacie à partir des tables du schéma (toutes pharmacies ou déjà filtrées).

    Les analyses ont été écrites pour un seul magasin : on leur donne les mêmes colonnes qu'avant.
      - ventes   : promo = 0 (les données V3 n'ont pas de promotion, seulement des TG et des vitrines) ;
      - produits : l'assortiment de la pharmacie, prix_vente_ttc / prix_achat_ht = son dernier tarif ;
      - commandes / receptions : une « commande » = une ligne de commande (un produit), reliée à sa réception.
    """
    adaptation_v3.verifier_code_pharmacie(pharmacie)
    t = {nom: convertir_dates(nom, df) for nom, df in tables.items()}

    def de(nom):
        df = t[nom]
        return df[df["code_pharmacie"] == pharmacie].drop(columns="code_pharmacie").reset_index(drop=True)

    ph = t["dim_pharmacie"].set_index("code_pharmacie").loc[pharmacie]
    tarif = (de("dim_tarif").sort_values("date_debut").groupby("code_produit").last()
             [["prix_achat_ht", "prix_vente_ttc"]])
    produits = (t["dim_produit"][t["dim_produit"]["code_produit"].isin(de("dim_assortiment")["code_produit"])]
                .merge(tarif, left_on="code_produit", right_index=True, how="left")
                .sort_values("code_produit").reset_index(drop=True))

    ventes = de("fait_ventes_stock")
    ventes["promo"] = 0

    diffusions = de("fait_diffusions")
    diffusions["ecran"] = "Pulse"
    diffusions["source"] = "diffusions_tg"

    c = de("fait_commandes")
    commandes = pd.DataFrame({
        "num_commande": c["id_ligne_commande"].astype(str), "num_commande_fournisseur": c["num_commande"],
        "semaine_commande": c["semaine_commande"], "code_produit": c["code_produit"],
        "qte_commandee": c["quantite_commandee"], "date_reception_prevue": c["date_livraison_prevue"]})
    r = de("fait_receptions")
    receptions = pd.DataFrame({
        "num_reception": r["num_reception"], "num_commande": r["id_ligne_commande"].astype(str),
        "semaine_reception": r["semaine_reception"], "code_produit": r["code_produit"],
        "qte_recue": r["quantite_recue"], "retard_sem": r["retard_sem"]})

    return Etoile(ventes=ventes, diffusions=diffusions, produits=produits, emplacements=de("dim_emplacement"),
                  commandes=commandes, receptions=receptions, pharmacie=pharmacie, nom_pharmacie=ph["nom"])


def charger_etoile(pharmacie: str = config.PHARMACIE_DEFAUT, dossier_entrepot: Path = config.DOSSIER_ENTREPOT,
                   dossier_controle: Path = config.DOSSIER_CONTROLE) -> Etoile:
    """Charge la vue d'une pharmacie depuis la V3 (seules ses lignes sont lues)."""
    tables = adaptation_v3.lire_tables_pharmacie(pharmacie, dossier_entrepot, dossier_controle, TABLES_ETOILE)
    return etoile_depuis_tables(tables, pharmacie)


def code_pharmacie(texte: str) -> str:
    """Type argparse de l'option --pharmacie : un code PH0000 bien formé."""
    try:
        return adaptation_v3.verifier_code_pharmacie(texte)
    except ValueError as erreur:
        raise argparse.ArgumentTypeError(str(erreur)) from erreur


def ajouter_option_pharmacie(parser, plusieurs: bool = False) -> None:
    """Ajoute l'option --pharmacie à un script (une seule, ou plusieurs avec plusieurs=True)."""
    if plusieurs:
        # Par défaut : toutes les pharmacies de l'entrepôt (liste vide si l'entrepôt n'existe pas encore).
        try:
            toutes = lister_pharmacies()
        except FileNotFoundError:
            toutes = []
        parser.add_argument("--pharmacie", nargs="+", type=code_pharmacie, default=toutes,
                            help="pharmacie(s) à traiter (défaut : toutes celles de l'entrepôt)")
    else:
        parser.add_argument("--pharmacie", type=code_pharmacie, default=config.PHARMACIE_DEFAUT,
                            help=f"pharmacie analysée (défaut : {config.PHARMACIE_DEFAUT})")


def nombre_simulations(texte: str) -> int:
    """Type argparse de l'option --simulations : un entier entre SIMULATIONS_MIN et SIMULATIONS_MAX."""
    try:
        n = int(texte)
    except ValueError as err:
        raise argparse.ArgumentTypeError(f"entier attendu : {texte}") from err
    if not config.SIMULATIONS_MIN <= n <= config.SIMULATIONS_MAX:
        raise argparse.ArgumentTypeError(
            f"entre {config.SIMULATIONS_MIN} et {config.SIMULATIONS_MAX} simulations (demandé : {n})")
    return n
