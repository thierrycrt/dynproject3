#!/usr/bin/env python3
"""Contrôle de cohérence d'un jeu de données raw v3 (indépendant du générateur).

Relit uniquement les fichiers CSV et vérifie :
  C01 équation de stock mensuelle : inventaire(m) = inventaire(m-1) + reçu + UG + dotations - ventes - démarque
  C02 journal des mouvements = sources (réceptions, ventes) pour chaque pharmacie x produit x mois
  C03 stock jamais négatif, jour par jour
  C04 chaque ligne de réception d'achat renvoie à une ligne de commande existante (même produit, même quantité)
  C05 quantité reçue <= commandée, UG reçues <= UG prévues, réception à la date de livraison prévue
  C06 toute commande livrable dans la période a sa réception
  C07 manquants "RUPTURE_FOURNISSEUR" uniquement pendant une rupture déclarée, et rien de livré pendant une rupture
  C08 UG reçues = palier des conditions commerciales
  C09 tickets : montant, nombre de lignes et d'articles = somme des lignes
  C10 ventes : produit référencé dans la pharmacie, jour ouvert, prix = tarif en vigueur
  C11 diffusions : produit référencé, pas de chevauchement sur un même emplacement

Usage : python controle_coherence.py --donnees data_raw
Code retour 0 si tout est cohérent, 1 sinon.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generateur.calendrier import jours_feries  # noqa: E402

CLE = ["code_pharmacie", "code_produit"]


def _filtrer(df: pd.DataFrame, pharmacies: set[str] | None) -> pd.DataFrame:
    """Ne garde que les lignes des pharmacies demandées (lecture par groupes pour les gros volumes)."""
    if pharmacies is None or df.empty:
        return df
    if "code_pharmacie" in df:
        code = df.code_pharmacie
    elif "id_ticket" in df:
        code = df.id_ticket.str[:6]
    elif "num_reception" in df:
        code = df.num_reception.str[4:10]
    elif "num_commande" in df:
        code = df.num_commande.str[4:10]
    else:
        return df
    return df[code.isin(pharmacies)]


def lire(chemin: Path, pharmacies: set[str] | None = None, **kw) -> pd.DataFrame:
    df = pd.read_csv(chemin, sep=";", decimal=",", encoding="utf-8", keep_default_na=False, na_values=[""],
                     dtype={"code_postal": str, "num_commande": str, "motif_ecart": str, "id_campagne": str}, **kw)
    return _filtrer(df, pharmacies)


def lire_mois(dossier: Path, table: str, pharmacies: set[str] | None = None) -> pd.DataFrame:
    fichiers = sorted(dossier.glob(f"{table}_*.csv"))
    if not fichiers:
        return pd.DataFrame()
    return pd.concat([lire(f, pharmacies) for f in fichiers], ignore_index=True)


@dataclass
class Rapport:
    resultats: dict = field(default_factory=dict)       # code -> (nb anomalies, exemple)

    def ajouter(self, code: str, libelle: str, anomalies: pd.DataFrame | int) -> None:
        n = anomalies if isinstance(anomalies, int) else len(anomalies)
        ex = "" if isinstance(anomalies, int) or n == 0 else anomalies.head(3).to_string(index=False)
        prev = self.resultats.get((code, libelle), (libelle, 0, ""))
        self.resultats[(code, libelle)] = (libelle, prev[1] + n, prev[2] or ex)

    @property
    def ok(self) -> bool:
        return all(n == 0 for _, n, _ in self.resultats.values())

    def afficher(self) -> None:
        for (code, _), (lib, n, ex) in sorted(self.resultats.items()):
            print(f"[{'OK ' if n == 0 else 'KO '}] {code} {lib} : {n} anomalie(s)")
            if n:
                print("      " + ex.replace("\n", "\n      "))


def controler(racine: Path, pharmacies: set[str] | None = None, R: Rapport | None = None) -> Rapport:
    racine = Path(racine)
    R = R or Rapport()
    F = pharmacies
    ref, ach, ven, sto, mkt, frs = (racine / d for d in ["referentiels", "achats", "ventes", "stock", "marketing", "fournisseurs"])
    assort = lire(ref / "assortiment.csv", F)[CLE]
    tarifs = lire(ref / "tarifs_vente.csv", F)
    cond = lire(ach / "conditions_commerciales.csv")
    rupt = lire(frs / "ruptures_fournisseurs.csv")
    for c in ("date_debut", "date_fin"):
        rupt[c] = pd.to_datetime(rupt[c])

    # -------- achats --------
    cmd_e = lire_mois(ach, "commandes_entetes", F)
    cmd_l = lire_mois(ach, "commandes_lignes", F)
    rec_e = lire_mois(ach, "receptions_entetes", F)
    rec_l = lire_mois(ach, "receptions_lignes", F)
    rec = rec_l.merge(rec_e[["num_reception", "code_pharmacie", "type_reception"]], on="num_reception", how="left")
    R.ajouter("C04", "réception sans entête", rec[rec.code_pharmacie.isna()])
    achat = rec[rec.type_reception == "COMMANDE"]
    j = achat.merge(cmd_l, on=["num_commande", "num_ligne"], how="left", suffixes=("", "_cmd"), indicator=True)
    R.ajouter("C04", "réception -> ligne de commande introuvable ou produit/quantité différents",
              j[(j._merge != "both") | (j.code_produit != j.code_produit_cmd) | (j.qte_commandee != j.qte_commandee_cmd)]
              [["num_reception", "num_commande", "num_ligne", "code_produit"]])
    j = j[j._merge == "both"].merge(cmd_e[["num_commande", "date_livraison_prevue"]], on="num_commande", how="left")
    R.ajouter("C05", "qte reçue > commandée ou UG > prévues ou date incohérente",
              j[(j.qte_recue > j.qte_commandee) | (j.qte_ug > j.qte_ug_prevue) |
                (j.date_reception != j.date_livraison_prevue) | (j.date_reception < j.date_commande)]
              [["num_reception", "code_produit", "qte_commandee", "qte_recue", "qte_ug"]])
    fin = pd.to_datetime(lire(sto / sorted(p.name for p in sto.glob("inventaires_*.csv"))[-1]).date_inventaire.max())
    att = cmd_l.merge(cmd_e[["num_commande", "date_livraison_prevue"]], on="num_commande")
    att = att[pd.to_datetime(att.date_livraison_prevue) <= fin]
    m = att.merge(achat[["num_commande", "num_ligne"]], on=["num_commande", "num_ligne"], how="left", indicator=True)
    R.ajouter("C06", "commande livrable sans réception", m[m._merge == "left_only"][["num_commande", "num_ligne", "code_produit"]])

    # ruptures
    jr = j.merge(rupt[["code_produit", "date_debut", "date_fin"]], on="code_produit", how="left")
    dc = pd.to_datetime(jr.date_commande)
    jr["en_rupt"] = (dc >= jr.date_debut) & (dc <= jr.date_fin)
    en_rupt = jr.groupby(["num_reception", "num_ligne"]).en_rupt.any().rename("en_rupt").reset_index()
    jj = j.merge(en_rupt, on=["num_reception", "num_ligne"])
    R.ajouter("C07", "manquant RUPTURE hors période de rupture",
              jj[(jj.motif_ecart == "RUPTURE_FOURNISSEUR") & ~jj.en_rupt][["num_reception", "code_produit", "date_commande"]])
    R.ajouter("C07", "produit livré pendant une rupture déclarée",
              jj[jj.en_rupt & (jj.qte_recue > 0)][["num_reception", "code_produit", "date_commande", "qte_recue"]])
    # UG
    ju = j.merge(cmd_e[["num_commande", "code_fournisseur"]], on="num_commande", how="left").merge(
        cond[["code_fournisseur", "code_produit", "palier_qte", "ug_par_palier"]], on=["code_fournisseur", "code_produit"],
        how="left")   # pas de condition (ex. grossiste) -> aucune UG attendue
    attendu = np.where(ju.palier_qte.notna(), (ju.qte_recue // ju.palier_qte.fillna(1)) * ju.ug_par_palier.fillna(0), 0)
    R.ajouter("C08", "UG reçues différentes des conditions commerciales",
              ju[ju.qte_ug != attendu][["num_reception", "code_produit", "qte_recue", "qte_ug"]])

    # -------- ventes --------
    feries = {d for a in range(2020, 2035) for d in jours_feries(a)}
    v_e = lire_mois(ven, "ventes_entetes", F)
    v_l = lire_mois(ven, "ventes_lignes", F)
    agg = v_l.groupby("id_ticket").agg(m=("montant_ttc", "sum"), n=("num_ligne", "size"), q=("quantite", "sum")).reset_index()
    t = v_e.merge(agg, on="id_ticket", how="left")
    R.ajouter("C09", "ticket incohérent avec ses lignes",
              t[(t.m.isna()) | ((t.montant_ttc - t.m).abs() > 0.005) | (t.nb_lignes != t.n) | (t.nb_articles != t.q)]
              [["id_ticket", "montant_ttc", "m", "nb_lignes", "n"]])
    R.ajouter("C09", "ligne sans ticket", len(set(v_l.id_ticket) - set(v_e.id_ticket)))
    vl = v_l.merge(v_e[["id_ticket", "code_pharmacie"]], on="id_ticket")
    m = vl.merge(assort, on=CLE, how="left", indicator=True)
    R.ajouter("C10", "vente d'un produit non référencé", m[m._merge == "left_only"][["id_ticket", "code_produit"]])
    dv = pd.to_datetime(v_e.date_vente)
    ferme = (dv.dt.weekday == 6) | dv.dt.date.isin(feries)
    R.ajouter("C10", "vente un jour de fermeture", v_e[ferme][["id_ticket", "date_vente"]])
    tar = tarifs.assign(_d=pd.to_datetime(tarifs.date_effet)).sort_values("_d")
    vl["date_vente"] = vl.date_vente.astype(str)
    px = pd.merge_asof(vl.assign(_d=pd.to_datetime(vl.date_vente)).sort_values("_d"),
                       tar[CLE + ["_d", "prix_vente_ttc"]], on="_d", by=CLE, direction="backward")
    R.ajouter("C10", "prix unitaire différent du tarif en vigueur",
              px[(px.prix_unitaire_ttc - px.prix_vente_ttc).abs() > 0.005][["id_ticket", "code_produit", "prix_unitaire_ttc",
                                                                             "prix_vente_ttc"]])

    # -------- stock --------
    rec["mois"] = rec.date_reception.str[:7]
    entrees = rec.assign(e=rec.qte_recue + rec.qte_ug).groupby(CLE + ["mois"]).e.sum()
    vl["mois"] = vl.date_vente.str[:7]
    sorties_v = vl.groupby(CLE + ["mois"]).quantite.sum()
    mv = lire_mois(sto, "mouvements_stock", F)
    mv["mois"] = mv.date_mouvement.str[:7]
    dem = -mv[mv.type_mouvement == "DEMARQUE"].groupby(CLE + ["mois"]).quantite.sum()
    inv = lire_mois(sto, "inventaires", F)
    inv["mois"] = inv.date_inventaire.str[:7]
    inv = inv.sort_values("date_inventaire")
    inv["stock_prec"] = inv.groupby(CLE).stock.shift()
    b = inv.dropna(subset=["stock_prec"]).set_index(CLE + ["mois"])
    b = b.join(entrees.rename("entrees")).join(sorties_v.rename("ventes")).join(dem.rename("demarque")).fillna(0)
    b["attendu"] = b.stock_prec + b.entrees - b.ventes - b.demarque
    R.ajouter("C01", "équation de stock mensuelle fausse",
              b[b.stock != b.attendu].reset_index()[CLE + ["mois", "stock_prec", "entrees", "ventes", "demarque", "stock"]])
    # C02 : journal des mouvements = sources
    src = pd.concat([
        rec[rec.qte_recue > 0].assign(type_mouvement="RECEPTION", q=rec.qte_recue)[CLE + ["mois", "type_mouvement", "q"]],
        rec[(rec.qte_ug > 0) & (rec.type_reception == "COMMANDE")].assign(type_mouvement="UNITES_GRATUITES", q=rec.qte_ug)
        [CLE + ["mois", "type_mouvement", "q"]],
        rec[rec.type_reception == "DOTATION_GRATUITE"].assign(type_mouvement="DOTATION_GRATUITE", q=rec.qte_ug)
        [CLE + ["mois", "type_mouvement", "q"]],
        vl.assign(type_mouvement="VENTE", q=-vl.quantite)[CLE + ["mois", "type_mouvement", "q"]],
    ]).groupby(CLE + ["mois", "type_mouvement"]).q.sum()
    jm = mv[mv.type_mouvement != "DEMARQUE"].groupby(CLE + ["mois", "type_mouvement"]).quantite.sum()
    cmp = pd.concat([src.rename("sources"), jm.rename("journal")], axis=1).fillna(0)
    R.ajouter("C02", "mouvements de stock différents des sources", cmp[cmp.sources != cmp.journal].reset_index())
    # C03 : stock jour par jour à partir de l'inventaire initial
    init = inv[inv.date_inventaire == inv.date_inventaire.min()].set_index(CLE).stock
    jour = mv.groupby(CLE + ["date_mouvement"]).quantite.sum().reset_index().sort_values(CLE + ["date_mouvement"])
    jour["cumul"] = jour.groupby(CLE).quantite.cumsum()
    jour = jour.join(init.rename("init"), on=CLE)
    jour["stock"] = jour.init.fillna(0) + jour.cumul
    R.ajouter("C03", "stock négatif", jour[jour.stock < 0][CLE + ["date_mouvement", "stock"]])

    # -------- diffusions --------
    dif = lire(mkt / "diffusions.csv", F)
    m = dif.merge(assort, on=CLE, how="left", indicator=True)
    R.ajouter("C11", "diffusion d'un produit non référencé", m[m._merge == "left_only"][["id_diffusion", "code_produit"]])
    per = dif.groupby(["id_emplacement", "date_debut"]).date_fin.max().reset_index().sort_values(["id_emplacement", "date_debut"])
    per["fin_prec"] = per.groupby("id_emplacement").date_fin.shift()
    R.ajouter("C11", "diffusions qui se chevauchent sur un emplacement", per[per.date_debut <= per.fin_prec])
    return R


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Contrôle de cohérence des données raw v3")
    ap.add_argument("--donnees", type=Path, required=True)
    ap.add_argument("--pharmacies", help="codes séparés par des virgules (ex. PH0000,PH0012) ; défaut : toutes")
    ap.add_argument("--groupe", type=int, default=0,
                    help="contrôler toutes les pharmacies par groupes de N (limite la mémoire sur le jeu complet)")
    a = ap.parse_args(argv)
    if not (a.donnees / "referentiels").is_dir():
        ap.error(f"{a.donnees} ne ressemble pas à un jeu de données v3 (dossier referentiels absent)")
    toutes = lire(a.donnees / "referentiels" / "pharmacies.csv").code_pharmacie.tolist()
    if a.pharmacies:
        choix = [c.strip() for c in a.pharmacies.split(",") if c.strip()]
        inconnues = set(choix) - set(toutes)
        if inconnues:
            ap.error(f"pharmacies inconnues : {sorted(inconnues)}")
        groupes = [set(choix)]
    elif a.groupe > 0:
        groupes = [set(toutes[i:i + a.groupe]) for i in range(0, len(toutes), a.groupe)]
    else:
        groupes = [None]
    r = Rapport()
    for i, g in enumerate(groupes):
        if g is not None and len(groupes) > 1:
            print(f"Groupe {i + 1}/{len(groupes)} ...", flush=True)
        controler(a.donnees, g, r)
    r.afficher()
    print("\nCOHÉRENT" if r.ok else "\nINCOHÉRENCES DÉTECTÉES")
    return 0 if r.ok else 1


if __name__ == "__main__":
    sys.exit(main())
