"""Orchestration : référentiels -> planning promo -> simulation par lots -> fichiers raw."""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import promo, referentiels as ref
from .calendrier import construire_calendrier
from .config import CODE_PHARMACIE_TEST, Config
from .ecriture import Ecrivain
from .simulation import (MOTIFS_DEMARQUE, STATUT_PARTIELLE, STATUT_RUPTURE, EntreeLot, simuler_lot)

MODES_PAIEMENT = np.array(["CB", "ESPECES", "SANS_CONTACT_MOBILE", "CHEQUE"])


def _rngs(cfg: Config, n: int) -> list[np.random.Generator]:
    return [np.random.default_rng(s) for s in np.random.SeedSequence(cfg.seed).spawn(n)]


def _rang(cles_triees: np.ndarray) -> np.ndarray:
    """Position (0, 1, 2...) de chaque élément dans son groupe ; les clés doivent être triées."""
    _, cnt = np.unique(cles_triees, return_counts=True)
    return np.arange(len(cles_triees)) - np.repeat(np.cumsum(cnt) - cnt, cnt)


# --------------------------------------------------------------------------
# Tickets de caisse
# --------------------------------------------------------------------------
def construire_tickets(v: dict, codes_ph: np.ndarray, prix: np.ndarray, an_idx: np.ndarray, date_str: np.ndarray,
                       date_compacte: np.ndarray, det: bool, rng: np.random.Generator):
    """v : ventes agrégées (jour, p, kg, nb_lignes, qte) -> (entêtes, lignes)."""
    n = len(v["qte"])
    if n == 0:
        return pd.DataFrame(), pd.DataFrame()
    nb = v["nb_lignes"].astype(np.int64)
    rep = np.repeat(np.arange(n), nb)
    debut = np.repeat(np.cumsum(nb) - nb, nb)
    premiere = (np.arange(len(rep)) - debut) == 0
    q = 1 + np.where(premiere, (v["qte"] - nb)[rep], 0)
    jour, p, kg = v["jour"][rep], v["p"][rep], v["kg"][rep]

    # regroupement des lignes en tickets, par pharmacie-jour
    grp = p.astype(np.int64) * 100_000 + jour
    o = np.lexsort((kg, grp))
    jour, p, kg, q, grp = jour[o], p[o], kg[o], q[o], grp[o]
    g_u, g_inv, g_n = np.unique(grp, return_inverse=True, return_counts=True)
    rang = _rang(grp)
    if det:
        local = rang // 2                                   # 2 lignes par ticket, toujours
    else:
        nt = np.maximum(1, np.round(g_n / rng.uniform(1.6, 2.0, len(g_n)))).astype(np.int64)
        local = (rng.random(len(grp)) * nt[g_inv]).astype(np.int64)
    cle_t = grp * 10_000 + local
    t_u, t_inv = np.unique(cle_t, return_inverse=True)
    # fusion d'un même produit présent deux fois dans un ticket
    cle_l = t_inv.astype(np.int64) * 100_000 + kg
    l_u, l_idx, l_inv = np.unique(cle_l, return_index=True, return_inverse=True)
    q = np.bincount(l_inv, weights=q).astype(np.int64)
    t_inv, kg, p, jour = t_inv[l_idx], kg[l_idx], p[l_idx], jour[l_idx]

    nT = len(t_u)
    t_grp = t_u // 10_000
    t_p, t_jour = t_grp // 100_000, t_grp % 100_000
    if det:
        r = _rang(t_grp)
        minutes = 9 * 60 + (r * 5) % (10 * 60)
        remise_t = np.zeros(nT, bool)
        paiement = np.zeros(nT, np.int64)
    else:
        u = rng.random(nT)
        minutes = np.where(u < 0.45, rng.normal(11.3 * 60, 60, nT),
                           np.where(u < 0.9, rng.normal(17.5 * 60, 65, nT), rng.uniform(9 * 60, 19.5 * 60, nT)))
        minutes = np.clip(minutes, 9 * 60, 19 * 60 + 29).astype(np.int64)
        remise_t = rng.random(nT) < 0.08                    # carte de fidélité -5 %
        paiement = rng.choice(4, size=nT, p=[0.78, 0.15, 0.05, 0.02])
    # numérotation des tickets dans l'ordre chronologique de la journée
    ordre = np.lexsort((minutes, t_grp))
    seq = np.empty(nT, np.int64)
    seq[ordre] = _rang(t_grp[ordre]) + 1
    id_ticket = (pd.Series(codes_ph[t_p]) + "-" + pd.Series(date_compacte[t_jour]) + "-" +
                 pd.Series(seq).astype(str).str.zfill(4)).to_numpy()

    pu = prix[p, kg, an_idx[jour]]
    brut = np.round(q * pu, 2)
    rem = np.where(remise_t[t_inv], np.round(brut * 0.05, 2), 0.0)
    mont = np.round(brut - rem, 2)
    o = np.lexsort((kg, t_inv))
    t_inv_o = t_inv[o]
    num_ligne = _rang(t_inv_o) + 1
    lignes = pd.DataFrame({"id_ticket": id_ticket[t_inv_o], "num_ligne": num_ligne, "code_produit_idx": kg[o],
                           "quantite": q[o], "prix_unitaire_ttc": pu[o], "remise_ttc": rem[o], "montant_ttc": mont[o],
                           "_date": date_str[jour[o]]})
    nb_l = np.bincount(t_inv, minlength=nT)
    entetes = pd.DataFrame({
        "id_ticket": id_ticket, "code_pharmacie": codes_ph[t_p], "date_vente": date_str[t_jour],
        "heure_vente": [f"{m // 60:02d}:{m % 60:02d}" for m in minutes],
        "nb_lignes": nb_l, "nb_articles": np.bincount(t_inv, weights=q, minlength=nT).astype(np.int64),
        "montant_ttc": np.round(np.bincount(t_inv, weights=mont, minlength=nT), 2),
        "remise_ttc": np.round(np.bincount(t_inv, weights=rem, minlength=nT), 2),
        "mode_paiement": MODES_PAIEMENT[paiement]})
    o2 = np.lexsort((entetes.heure_vente.to_numpy(), entetes.date_vente.to_numpy(), entetes.code_pharmacie.to_numpy()))
    return entetes.iloc[o2], lignes


# --------------------------------------------------------------------------
def generer(cfg: Config, sortie: Path, journal=print) -> dict:
    t0 = time.time()
    r_ref, r_prix, r_promo, r_lots = _rngs(cfg, 4)
    ecr = Ecrivain(sortie)

    # ---------------- calendrier ----------------
    T = cfg.n_jours
    dates, ouvert_ext, jsem, jan = construire_calendrier(cfg.date_debut, T + 60)
    dix = pd.DatetimeIndex(dates)
    date_str = dix.strftime("%Y-%m-%d").to_numpy()
    date_cpt = dix.strftime("%Y%m%d").to_numpy()
    fin_mois = np.r_[dix.month[1:] != dix.month[:-1], True][:T]
    prochain = np.empty(T + 60, np.int64)
    nxt = T + 59
    for t in range(T + 59, -1, -1):
        if ouvert_ext[t]:
            nxt = t
        prochain[t] = nxt
    cal = {"ouvert_ext": ouvert_ext, "jsem": jsem, "jan": jan, "fin_mois": fin_mois, "prochain_ouvert": prochain}
    annee = dix.year.to_numpy()
    an_idx = (annee - annee[0]).astype(np.int64)

    # ---------------- référentiels ----------------
    fourn = ref.fournisseurs()
    prod = ref.produits(cfg, r_ref)
    cond = ref.conditions_commerciales(prod, cfg, r_ref)
    rupt = ref.ruptures_fournisseurs(prod, cfg, r_ref)
    pharma = ref.pharmacies(cfg, r_ref)
    emps = ref.emplacements(pharma)
    assort = ref.assortiments(pharma, prod, cfg, r_ref)
    camp = promo.campagnes(prod, cfg, r_promo)
    journal(f"Référentiels : {len(pharma)} pharmacies, {len(prod)} produits, {len(rupt)} ruptures, {len(camp)} campagnes")

    codes_prod = prod.code_produit.to_numpy()
    idx_prod = {c: i for i, c in enumerate(codes_prod)}
    labos = [c for c, *_ in ref.LABOS]
    labo_idx = prod.code_fournisseur_labo.map({c: i for i, c in enumerate(labos)}).to_numpy()
    cats = list(dict.fromkeys(prod.categorie))
    palier = np.zeros(len(prod), np.int64); ug_par = np.zeros(len(prod), np.int64)
    ci = cond.code_produit.map(idx_prod).to_numpy()
    palier[ci] = cond.palier_qte.to_numpy(); ug_par[ci] = cond.ug_par_palier.to_numpy()
    rupture_jour = np.zeros((T, len(prod)), bool)
    for r in rupt.itertuples():
        rupture_jour[(r.date_debut - cfg.date_debut).days:(r.date_fin - cfg.date_debut).days + 1, idx_prod[r.code_produit]] = True
    tab_prod = {"popularite": prod.popularite.to_numpy(), "cat_idx": prod.categorie.map(cats.index).to_numpy(),
                "categories": cats, "colis": prod.conditionnement.to_numpy(), "labo_idx": labo_idx, "n_labos": len(labos),
                "palier": palier, "ug_par": ug_par, "delai_labo": np.array([d for _, _, d, _ in ref.LABOS]),
                "rupture_jour": rupture_jour}
    code_fourn_labo = np.array(labos)
    prix_achat = prod.prix_achat_ht.to_numpy()

    # ---------------- écriture des référentiels ----------------
    ecr.ecrire("referentiels", "fournisseurs", fourn)
    ecr.ecrire("referentiels", "produits", prod.drop(columns=["popularite"]).rename(
        columns={"code_fournisseur_labo": "code_laboratoire"}).assign(prix_achat_ht=prod.prix_achat_ht.round(2)))
    ecr.ecrire("referentiels", "pharmacies", pharma.drop(columns=["facteur_volume", "indice_prix"]))
    ecr.ecrire("referentiels", "emplacements", emps)
    ecr.ecrire("achats", "conditions_commerciales", cond)
    ecr.ecrire("fournisseurs", "ruptures_fournisseurs", rupt)
    ecr.ecrire("marketing", "campagnes", camp[["id_campagne", "libelle", "marque", "categorie", "date_debut", "date_fin",
                                               "nb_semaines"]].assign(produits=camp.produits.str.join(",")))

    # ---------------- planning promo ----------------
    diffs, dots = [], []
    for i, r in enumerate(pharma.itertuples()):
        d_, o_ = promo.diffusions_pharmacie(r.code_pharmacie, r.taille, emps[emps.code_pharmacie == r.code_pharmacie],
                                            assort[i], prod, camp, cfg, r_promo)
        diffs += d_; dots += o_
    diff = pd.DataFrame(diffs, columns=promo.COLS_DIFF)
    dot = pd.DataFrame(dots, columns=promo.COLS_DOT)
    ph_index = {c: i for i, c in enumerate(pharma.code_pharmacie)}
    diff["_p"] = diff.code_pharmacie.map(ph_index); diff["_k"] = diff.code_produit.map(idx_prod)
    dot["_p"] = dot.code_pharmacie.map(ph_index); dot["_k"] = dot.code_produit.map(idx_prod)
    camp_ids = [""] + camp.id_campagne.tolist()
    dot["_src"] = dot.id_campagne.map({c: i for i, c in enumerate(camp_ids)})
    ecr.ecrire("marketing", "diffusions", diff.assign(
        date_debut=date_str[diff.jour_debut], date_fin=date_str[diff.jour_fin])[
        ["id_diffusion", "code_pharmacie", "id_emplacement", "type_emplacement", "code_produit", "date_debut", "date_fin",
         "nb_semaines", "id_campagne"]])
    journal(f"Diffusions : {len(diff)} (TG + vitrines), dotations gratuites prévues : {len(dot)}")

    # ---------------- lots ----------------
    lots = []
    debut_reel = 0
    if cfg.avec_pharmacie_test:
        lots.append([0]); debut_reel = 1
    reels = list(range(debut_reel, len(pharma)))
    lots += [reels[i:i + cfg.taille_lot] for i in range(0, len(reels), cfg.taille_lot)]
    rngs_lots = [np.random.default_rng(s) for s in np.random.SeedSequence([cfg.seed, 7]).spawn(len(lots))]
    verite = []
    codes_ph_all = pharma.code_pharmacie.to_numpy()
    grossiste_ph = pharma.grossiste_principal.to_numpy()
    ppc = prod.prix_public_conseille_ttc.to_numpy()

    for n_lot, (membres, rng) in enumerate(zip(lots, rngs_lots)):
        tl = time.time()
        membres = np.array(membres)
        det = bool(cfg.avec_pharmacie_test and membres[0] == 0)
        A = assort[membres]
        P = len(membres)
        codes_ph = codes_ph_all[membres]
        # tarifs de vente : prix libres par pharmacie, révision au 1er janvier
        n_ans = int(an_idx[T - 1]) + 1
        prix = np.zeros((P, len(prod), n_ans))
        for j, m in enumerate(membres):
            base = ppc[A[j]] if det else ppc[A[j]] * pharma.indice_prix.iat[m] * rng.lognormal(0, 0.03, len(A[j]))
            for a in range(n_ans):
                hausse = 1.0 if det else (1 + rng.uniform(0, 0.04, len(A[j]))) ** a
                prix[j, A[j], a] = np.floor(base * hausse) + (0.9 if det else rng.choice([0.5, 0.9, 0.95, 0.99], len(A[j])))
        tarifs = []
        for a in range(n_ans):
            d_eff = cfg.date_debut if a == 0 else pd.Timestamp(int(annee[0]) + a, 1, 1).date()
            pp, kk = np.repeat(np.arange(P), A.shape[1]), A.ravel()
            tarifs.append(pd.DataFrame({"code_pharmacie": codes_ph[pp], "code_produit": codes_prod[kk],
                                        "date_effet": d_eff, "prix_vente_ttc": prix[pp, kk, a].round(2)}))
        ecr.ecrire("referentiels", "tarifs_vente", pd.concat(tarifs))

        sel_d = diff[diff._p.isin(membres)]
        sel_o = dot[dot._p.isin(membres)]
        loc = {m: j for j, m in enumerate(membres)}
        entree = EntreeLot(
            assort=A, facteur_volume=pharma.facteur_volume.to_numpy()[membres], taille=pharma.taille.to_numpy()[membres],
            deterministe=det,
            diffusions={"p": sel_d._p.map(loc).to_numpy(np.int64), "kg": sel_d._k.to_numpy(np.int64),
                        "debut": sel_d.jour_debut.to_numpy(np.int64), "fin": sel_d.jour_fin.to_numpy(np.int64),
                        "uplift": sel_d.uplift_reel.to_numpy(float),
                        "est_tg": (sel_d.type_emplacement == "TETE_GONDOLE").to_numpy()},
            dotations={"p": sel_o._p.map(loc).to_numpy(np.int64), "kg": sel_o._k.to_numpy(np.int64),
                       "jour": sel_o.jour.to_numpy(np.int64), "qte": sel_o.quantite.to_numpy(np.int64),
                       "src": sel_o._src.to_numpy(np.int64)})
        s = simuler_lot(entree, tab_prod, cal, cfg, rng)
        fourn_cell = np.where(s.fournisseur_cellule >= 0, code_fourn_labo[np.maximum(s.fournisseur_cellule, 0)],
                              grossiste_ph[membres][:, None])

        # assortiment
        pp, kk = np.repeat(np.arange(P), A.shape[1]), np.tile(np.arange(A.shape[1]), P)
        ecr.ecrire("referentiels", "assortiment", pd.DataFrame({
            "code_pharmacie": codes_ph[pp], "code_produit": codes_prod[A[pp, kk]],
            "canal": np.where(s.fournisseur_cellule[pp, kk] >= 0, "DIRECT_LABO", "GROSSISTE"),
            "code_fournisseur_habituel": fourn_cell[pp, kk], "stock_cible_initial": s.seuil_commande[pp, kk]}))

        # inventaires (stock initial + fin de chaque mois)
        inv = [(-1, s.stock_initial)] + s.inventaires
        for t_inv, st in inv:
            d_inv = (pd.Timestamp(cfg.date_debut) - pd.Timedelta(days=1)).strftime("%Y-%m-%d") if t_inv < 0 else date_str[t_inv]
            ecr.ecrire("stock", f"inventaires_{d_inv[:7]}", pd.DataFrame({
                "date_inventaire": d_inv, "code_pharmacie": codes_ph[pp], "code_produit": codes_prod[A[pp, kk]],
                "stock": st[pp, kk]}))

        # ventes
        ent, lig = construire_tickets(s.ventes, codes_ph, prix, an_idx, date_str, date_cpt, det, rng)
        if len(lig):
            lig.insert(2, "code_produit", codes_prod[lig.pop("code_produit_idx").to_numpy()])
            ecr.ecrire_par_mois("ventes", "ventes_entetes", ent, "date_vente")
            _ecrire_lignes(ecr, lig)

        # commandes & réceptions
        c = s.commandes
        if len(c["qte"]):
            fcode = np.where(c["fournisseur"] >= 0, code_fourn_labo[np.maximum(c["fournisseur"], 0)],
                             grossiste_ph[membres][c["p"]])
            df = pd.DataFrame({"p": c["p"], "jour": c["jour"], "f": fcode, "kg": c["kg"], "qte": c["qte"],
                               "ug_prevue": c["ug_prevue"], "livre": c["livre"], "ug_livre": c["ug_livre"],
                               "jour_liv": c["jour_livraison"], "statut": c["statut"]})
            df = df.sort_values(["p", "jour", "f", "kg"], kind="stable").reset_index(drop=True)
            cle = df.p.astype(str) + "|" + df.jour.astype(str) + "|" + df.f
            df["_nouv"] = (cle != cle.shift()).astype(np.int64)
            seq_ph = df.groupby("p")["_nouv"].cumsum().to_numpy()
            df["num_commande"] = ["CMD-" + a + "-" + f"{b:06d}" for a, b in zip(codes_ph[df.p], seq_ph)]
            df["num_ligne"] = df.groupby("num_commande").cumcount() + 1
            df["code_produit"] = codes_prod[df.kg]
            grossiste = df.f.str.startswith("GRS").to_numpy()
            df["prix_achat_ht"] = np.round(prix_achat[df.kg] * np.where(grossiste, 1.08, 1.0), 2)
            df["montant_ht"] = np.round(df.qte * df.prix_achat_ht, 2)
            df["date_commande"] = date_str[df.jour]
            df["date_livraison_prevue"] = date_str[df.jour_liv]
            df["code_pharmacie"] = codes_ph[df.p]
            ent_c = df.groupby("num_commande", sort=False).agg(
                code_pharmacie=("code_pharmacie", "first"), code_fournisseur=("f", "first"),
                date_commande=("date_commande", "first"), date_livraison_prevue=("date_livraison_prevue", "first"),
                nb_lignes=("num_ligne", "size"), montant_ht=("montant_ht", "sum")).reset_index()
            ent_c["montant_ht"] = ent_c.montant_ht.round(2)
            ecr.ecrire_par_mois("achats", "commandes_entetes", ent_c, "date_commande")
            ecr.ecrire_par_mois("achats", "commandes_lignes", df[["num_commande", "num_ligne", "code_produit", "qte",
                                                                   "ug_prevue", "prix_achat_ht", "montant_ht", "date_commande"]]
                                .rename(columns={"qte": "qte_commandee", "ug_prevue": "qte_ug_prevue"}), "date_commande")

            rec = df[df.jour_liv < T].copy()
            rec["num_reception"] = rec.num_commande.str.replace("CMD-", "REC-", regex=False)
            rec["date_reception"] = date_str[rec.jour_liv]
            rec["motif_ecart"] = np.select([rec.statut == STATUT_RUPTURE, rec.statut == STATUT_PARTIELLE],
                                           ["RUPTURE_FOURNISSEUR", "LIVRAISON_PARTIELLE"], "")
            ent_r = rec.groupby("num_reception", sort=False).agg(
                code_pharmacie=("code_pharmacie", "first"), code_fournisseur=("f", "first"),
                num_commande=("num_commande", "first"), date_reception=("date_reception", "first")).reset_index()
            ent_r["type_reception"] = "COMMANDE"
            lig_r = rec[["num_reception", "num_ligne", "num_commande", "code_produit", "qte", "livre", "ug_livre",
                         "motif_ecart", "date_reception"]].rename(
                columns={"qte": "qte_commandee", "livre": "qte_recue", "ug_livre": "qte_ug"})
            mvts = [pd.DataFrame({"date_mouvement": rec.date_reception, "code_pharmacie": rec.code_pharmacie,
                                  "code_produit": rec.code_produit, "type_mouvement": "RECEPTION",
                                  "quantite": rec.livre, "reference": rec.num_reception})[rec.livre > 0],
                    pd.DataFrame({"date_mouvement": rec.date_reception, "code_pharmacie": rec.code_pharmacie,
                                  "code_produit": rec.code_produit, "type_mouvement": "UNITES_GRATUITES",
                                  "quantite": rec.ug_livre, "reference": rec.num_reception})[rec.ug_livre > 0]]
        else:
            ent_r = lig_r = pd.DataFrame(); mvts = []

        # dotations gratuites -> réceptions sans commande
        o = s.dotations
        if len(o["qte"]):
            dd = pd.DataFrame({"p": o["p"], "jour": o["jour"], "kg": o["kg"], "qte": o["qte"], "src": o["src"]})
            dd["code_pharmacie"] = codes_ph[dd.p]
            dd["f"] = code_fourn_labo[tab_prod["labo_idx"][dd.kg]]
            dd["num_reception"] = ("DOT-" + dd.code_pharmacie + "-" + pd.Series(date_cpt[dd.jour]) + "-" + dd.f).to_numpy()
            dd["num_ligne"] = dd.groupby("num_reception").cumcount() + 1
            dd["date_reception"] = date_str[dd.jour]
            dd["code_produit"] = codes_prod[dd.kg]
            e2 = dd.groupby("num_reception", sort=False).agg(code_pharmacie=("code_pharmacie", "first"),
                                                             code_fournisseur=("f", "first"),
                                                             date_reception=("date_reception", "first")).reset_index()
            e2["num_commande"] = ""; e2["type_reception"] = "DOTATION_GRATUITE"
            l2 = pd.DataFrame({"num_reception": dd.num_reception, "num_ligne": dd.num_ligne, "num_commande": "",
                               "code_produit": dd.code_produit, "qte_commandee": 0, "qte_recue": 0, "qte_ug": dd.qte,
                               "motif_ecart": "", "date_reception": dd.date_reception})
            ent_r = pd.concat([ent_r, e2]); lig_r = pd.concat([lig_r, l2])
            mvts.append(pd.DataFrame({"date_mouvement": dd.date_reception, "code_pharmacie": dd.code_pharmacie,
                                      "code_produit": dd.code_produit, "type_mouvement": "DOTATION_GRATUITE",
                                      "quantite": dd.qte, "reference": dd.num_reception}))
        if len(ent_r):
            ecr.ecrire_par_mois("achats", "receptions_entetes", ent_r[["num_reception", "code_pharmacie", "code_fournisseur",
                                                                      "num_commande", "date_reception", "type_reception"]],
                                "date_reception")
            ecr.ecrire_par_mois("achats", "receptions_lignes", lig_r, "date_reception")

        # mouvements de stock : ventes (agrégées par jour) et démarque
        v = s.ventes
        if len(v["qte"]):
            mvts.append(pd.DataFrame({"date_mouvement": date_str[v["jour"]], "code_pharmacie": codes_ph[v["p"]],
                                      "code_produit": codes_prod[v["kg"]], "type_mouvement": "VENTE", "quantite": -v["qte"],
                                      "reference": "VENTES_DU_JOUR"}))
        dm = s.demarque
        if len(dm["qte"]):
            mvts.append(pd.DataFrame({"date_mouvement": date_str[dm["jour"]], "code_pharmacie": codes_ph[dm["p"]],
                                      "code_produit": codes_prod[dm["kg"]], "type_mouvement": "DEMARQUE",
                                      "quantite": -dm["qte"], "reference": MOTIFS_DEMARQUE[dm["motif"]]}))
        if mvts:
            mv = pd.concat(mvts, ignore_index=True)
            ordre_type = mv.type_mouvement.map({"RECEPTION": 0, "UNITES_GRATUITES": 1, "DOTATION_GRATUITE": 2,
                                                "VENTE": 3, "DEMARQUE": 4})
            mv = mv.assign(_o=ordre_type).sort_values(["date_mouvement", "code_pharmacie", "code_produit", "_o"],
                                                      kind="stable").drop(columns="_o")
            ecr.ecrire_par_mois("stock", "mouvements_stock", mv, "date_mouvement")

        # vérité terrain
        vd = s.verite_diffusions
        verite.append(pd.DataFrame({"id_diffusion": sel_d.id_diffusion.to_numpy(), "uplift_reel": sel_d.uplift_reel.round(3).to_numpy(),
                                    "demande_base_attendue": vd["base"].round(2), "demande_incrementale_attendue": vd["incr"].round(2),
                                    "effet_report_apres": vd["post"].round(2), "ventes_pendant": vd["vendu"],
                                    "ventes_perdues_pendant": vd["perdu"]}))
        lost = [pd.DataFrame({"mois": date_str[t][:7], "code_pharmacie": codes_ph[ip], "code_produit": codes_prod[kg],
                              "demande_non_servie": q}) for t, ip, kg, q in s.perdues_mois if len(q)]
        if lost:
            ecr.ecrire("_verite_terrain", "ventes_perdues_mensuelles", pd.concat(lost))
        journal(f"Lot {n_lot + 1}/{len(lots)} ({P} pharmacie(s){' - TEST' if det else ''}) : "
                f"{int(s.ventes['qte'].sum()):,} unités vendues en {time.time() - tl:.1f} s".replace(",", " "))

    if verite:
        ecr.ecrire("_verite_terrain", "uplift_diffusions", pd.concat(verite))
    manifeste = {"parametres": {k: str(v) for k, v in cfg.__dict__.items()}, "fichiers": ecr.compteurs,
                 "duree_secondes": round(time.time() - t0, 1)}
    (Path(sortie) / "manifeste.json").write_text(json.dumps(manifeste, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifeste


def _ecrire_lignes(ecr: Ecrivain, lig: pd.DataFrame) -> None:
    d = lig.pop("_date")
    ecr.ecrire_par_mois("ventes", "ventes_lignes", lig.assign(date_vente=d.to_numpy()), "date_vente")
