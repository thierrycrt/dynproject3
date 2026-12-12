"""Simulation jour par jour d'un lot de pharmacies (vectorisée avec numpy).

Ordre des opérations pour un jour ouvert :
  1. réceptions du jour (commandes livrées + unités gratuites + dotations gratuites)
  2. ventes (limitées au stock disponible ; la demande non servie est perdue)
  3. démarque (vol, casse, périmés)
  4. passage des commandes (politique de réapprovisionnement "order-up-to")
Un jour fermé (dimanche, jour férié) : aucune vente, aucune livraison, aucune commande.

Équation garantie pour chaque pharmacie x produit :
  stock(fin) = stock(début) + reçu + UG reçues + dotations - vendu - démarque  (jamais < 0)
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .calendrier import POIDS_JOUR, facteur_saison

TAMPON = 48          # taille du tampon circulaire des livraisons (jours)
STATUT_COMPLETE, STATUT_PARTIELLE, STATUT_RUPTURE = 0, 1, 2
MOTIFS_DEMARQUE = np.array(["VOL", "CASSE", "PERIME"])


@dataclass
class EntreeLot:
    """Tout ce dont la simulation a besoin pour un lot de P pharmacies."""
    assort: np.ndarray            # (P, K) indices produits globaux, triés par ligne
    facteur_volume: np.ndarray    # (P,)
    taille: np.ndarray            # (P,) str
    deterministe: bool            # True uniquement pour la pharmacie test
    diffusions: dict              # tableaux : p, kg, debut, fin, uplift, est_tg
    dotations: dict               # tableaux : p, kg, jour, qte


@dataclass
class SortieLot:
    stock_initial: np.ndarray = None
    ventes: dict = field(default_factory=dict)
    demarque: dict = field(default_factory=dict)
    commandes: dict = field(default_factory=dict)
    dotations: dict = field(default_factory=dict)
    inventaires: list = field(default_factory=list)       # [(jour, stock (P,K))]
    perdues_mois: list = field(default_factory=list)      # [(jour_fin_mois, p, kg, qte)]
    verite_diffusions: dict = field(default_factory=dict)
    fournisseur_cellule: np.ndarray = None                # (P, K) code fournisseur habituel
    seuil_commande: np.ndarray = None                     # (P, K) stock cible moyen


def _concat(morceaux: list[dict], cles: list[str]) -> dict:
    if not morceaux:
        return {c: np.empty(0, dtype=np.int64) for c in cles}
    return {c: np.concatenate([m[c] for m in morceaux]) for c in cles}


def simuler_lot(e: EntreeLot, prod: dict, cal: dict, cfg, rng: np.random.Generator) -> SortieLot:
    """prod : tableaux catalogue (popularite, cat_idx, categories, colis, labo_idx, palier, ug_par, delai_labo,
    rupture_jour (T, n_prod) bool) ; cal : ouvert_ext, jsem, jan, fin_mois (bool), prochain_ouvert."""
    A = e.assort
    P, K = A.shape
    T = cfg.n_jours
    det = e.deterministe
    rows = np.arange(P)[:, None]

    # ---------------- paramètres par cellule (pharmacie x produit) ----------------
    pop = prod["popularite"][A]
    if det:
        lam0 = pop.copy()
        tendance = np.zeros(P)
    else:
        lam0 = pop * e.facteur_volume[:, None] * rng.lognormal(0, 0.35, size=(P, K))
        tendance = rng.normal(0.02, 0.04, size=P)          # croissance annuelle par pharmacie
    cat = prod["cat_idx"][A]
    n_labos = prod["n_labos"]
    labo = prod["labo_idx"][A]
    colis_labo = prod["colis"][A]
    delai_labo = prod["delai_labo"][labo]

    # cadence de commande directe labo : jour de semaine + période (1 ou 2 semaines)
    if det:
        jour_cmd = np.zeros((P, n_labos), dtype=np.int8)
        per_sem = np.ones((P, n_labos), dtype=np.int8)
        phase = np.zeros((P, n_labos), dtype=np.int8)
    else:
        jour_cmd = rng.integers(0, 5, size=(P, n_labos)).astype(np.int8)
        p14 = np.array([{"petite": 0.6, "moyenne": 0.3, "grande": 0.1}[t] for t in e.taille])
        per_sem = np.where(rng.random((P, n_labos)) < p14[:, None], 2, 1).astype(np.int8)
        phase = rng.integers(0, 2, size=(P, n_labos)).astype(np.int8)
    revue_jours = np.where(per_sem[rows, labo] == 2, 14, 7)

    # canal : direct labo si le besoin sur un cycle justifie au moins 1/4 de colis, sinon grossiste
    besoin_cycle = lam0 * (revue_jours + delai_labo)
    direct = besoin_cycle >= colis_labo / 4.0
    colis = np.where(direct, colis_labo, 1)
    delai = np.where(direct, delai_labo, 1)
    horizon = np.where(direct, revue_jours + delai_labo, 3)
    palier = np.where(direct, prod["palier"][A], 0)
    ug_par = np.where(direct, prod["ug_par"][A], 0)
    fournisseur = np.where(direct, labo, -1)       # -1 = grossiste principal de la pharmacie

    # saisonnalité (C, T)
    if det:
        saison = np.ones((len(prod["categories"]), T))
    else:
        saison = np.vstack([facteur_saison(c, cal["jan"][:T]) for c in prod["categories"]])

    # ---------------- diffusions : effets jour par jour ----------------
    d = e.diffusions
    nd = len(d["p"])
    d_k = np.array([np.searchsorted(A[p], kg) for p, kg in zip(d["p"], d["kg"])], dtype=np.int64)
    if nd:
        assert np.all(A[d["p"], d_k] == d["kg"]), "diffusion sur un produit hors assortiment"
    ent_t, ent_d, ent_f, ent_post = [], [], [], []
    for i in range(nd):
        j0, j1, u = int(d["debut"][i]), int(d["fin"][i]), float(d["uplift"][i])
        jours = np.arange(j0, j1 + 1)
        f = np.full(len(jours), u)
        if not det:
            f[:2] = 1 + (u - 1) * 0.6                     # montée en puissance
            post = np.arange(j1 + 1, min(j1 + 8, T))     # report d'achat après la diffusion
            ent_t.append(post); ent_d.append(np.full(len(post), i))
            ent_f.append(np.full(len(post), 0.85 if u > 1.5 else 0.93)); ent_post.append(np.ones(len(post), bool))
        ent_t.append(jours); ent_d.append(np.full(len(jours), i)); ent_f.append(f); ent_post.append(np.zeros(len(jours), bool))
    if ent_t:
        ent_t = np.concatenate(ent_t); ent_d = np.concatenate(ent_d)
        ent_f = np.concatenate(ent_f); ent_post = np.concatenate(ent_post)
        o = np.argsort(ent_t, kind="stable")
        ent_t, ent_d, ent_f, ent_post = ent_t[o], ent_d[o], ent_f[o], ent_post[o]
    else:
        ent_t = ent_d = np.empty(0, np.int64); ent_f = np.empty(0); ent_post = np.empty(0, bool)
    bornes = np.searchsorted(ent_t, np.arange(T + 1))
    attente_tg = np.where(d["est_tg"], 1.8, 1.2) if not det else np.asarray(d["uplift"], float)
    v_base = np.zeros(nd); v_incr = np.zeros(nd); v_post = np.zeros(nd)
    v_vendu = np.zeros(nd, np.int64); v_perdu = np.zeros(nd, np.int64)

    # ---------------- dotations gratuites ----------------
    dot = e.dotations
    dot_k = np.array([np.searchsorted(A[p], kg) for p, kg in zip(dot["p"], dot["kg"])], dtype=np.int64)
    dot_jour = cal["prochain_ouvert"][np.asarray(dot["jour"], dtype=np.int64)] if len(dot["p"]) else np.empty(0, np.int64)
    garde = dot_jour < T
    dot_p, dot_k, dot_jour, dot_q = np.asarray(dot["p"])[garde], dot_k[garde], dot_jour[garde], np.asarray(dot["qte"])[garde]
    dot_ordre = np.argsort(dot_jour, kind="stable")
    dot_p, dot_k, dot_jour, dot_q = dot_p[dot_ordre], dot_k[dot_ordre], dot_jour[dot_ordre], dot_q[dot_ordre]
    dot_bornes = np.searchsorted(dot_jour, np.arange(T + 1))

    def prevision(t: int) -> np.ndarray:
        """Demande journalière attendue par le pharmacien (inclut les TG planifiées)."""
        f = lam0 * saison[cat, t] * (1 + tendance[:, None]) ** (t / 365.0)
        m = (d["debut"] <= t + 14) & (d["fin"] >= t) if nd else np.zeros(0, bool)
        if m.any():
            pl = np.ones((P, K))
            np.maximum.at(pl, (d["p"][m], d_k[m]), attente_tg[m])
            f = f * pl
        return f

    def stock_cible(f: np.ndarray) -> np.ndarray:
        b = f * horizon
        return np.maximum(1, np.ceil(b + 1.3 * np.sqrt(b))).astype(np.int64)

    # ---------------- état initial ----------------
    S0 = stock_cible(prevision(0))
    stock = S0.copy() if det else np.round(S0 * rng.uniform(0.6, 1.3, size=(P, K))).astype(np.int64)
    sortie = SortieLot(stock_initial=stock.copy(), seuil_commande=S0)
    sortie.fournisseur_cellule = fournisseur
    en_cours = np.zeros((P, K), np.int64)                  # quantité commandée non encore livrée (vue pharmacien)
    buf_attendu = np.zeros((TAMPON, P, K), np.int64)
    buf_recu = np.zeros((TAMPON, P, K), np.int64)
    dernier_manquant = np.full((P, K), -99, np.int64)
    acc = np.zeros((P, K))                                 # accumulateur de la pharmacie test
    perdues = np.zeros((P, K), np.int64)
    mult = np.ones((P, K))

    m_ventes, m_dem, m_cmd = [], [], []
    ouvert, jsem = cal["ouvert_ext"], cal["jsem"]
    rupture = prod["rupture_jour"]
    nxt = cal["prochain_ouvert"]

    for t in range(T):
        tb = t % TAMPON
        if ouvert[t]:
            # 1) réceptions
            stock += buf_recu[tb]
            en_cours -= buf_attendu[tb]
            a, b = dot_bornes[t], dot_bornes[t + 1]
            if b > a:
                np.add.at(stock, (dot_p[a:b], dot_k[a:b]), dot_q[a:b])

            # 2) demande et ventes
            a, b = bornes[t], bornes[t + 1]
            if b > a:
                dd = ent_d[a:b]
                np.multiply.at(mult, (d["p"][dd], d_k[dd]), ent_f[a:b])
            if det:
                lam_base = lam0
                acc += lam_base * mult
                unites = np.floor(acc).astype(np.int64)
                acc -= unites
                lignes = unites.copy()
            else:
                lam_base = lam0 * saison[cat, t] * POIDS_JOUR[jsem[t]] * (1 + tendance[:, None]) ** (t / 365.0)
                lignes = rng.poisson(lam_base * mult * rng.gamma(2.0, 0.5, size=(P, K)))
                unites = lignes + rng.poisson(0.12 * lignes)
            vendu = np.minimum(unites, stock)
            perdu = unites - vendu
            stock -= vendu
            perdues += perdu
            if b > a:
                pp, kk = d["p"][dd], d_k[dd]
                lb = lam_base[pp, kk]
                post = ent_post[a:b]
                np.add.at(v_base, dd[~post], lb[~post])
                np.add.at(v_incr, dd[~post], lb[~post] * (ent_f[a:b][~post] - 1))
                np.add.at(v_post, dd[post], lb[post] * (ent_f[a:b][post] - 1))
                np.add.at(v_vendu, dd[~post], vendu[pp, kk][~post])
                np.add.at(v_perdu, dd[~post], perdu[pp, kk][~post])
                mult[pp, kk] = 1.0
            ip, ik = np.nonzero(vendu)
            if len(ip):
                m_ventes.append({"jour": np.full(len(ip), t), "p": ip, "kg": A[ip, ik],
                                 "nb_lignes": np.maximum(1, np.minimum(lignes[ip, ik], vendu[ip, ik])),
                                 "qte": vendu[ip, ik]})

            # 3) démarque
            if not det:
                pdem = np.clip(0.006 * lam_base, 0, 0.05) * (stock > 0)
                ip, ik = np.nonzero(rng.random((P, K)) < pdem)
                if len(ip):
                    stock[ip, ik] -= 1
                    m_dem.append({"jour": np.full(len(ip), t), "p": ip, "kg": A[ip, ik], "qte": np.ones(len(ip), np.int64),
                                  "motif": rng.choice(3, size=len(ip), p=[0.5, 0.25, 0.25])})

            # 4) commandes
            semaine = t // 7
            revue_labo = (jour_cmd == jsem[t]) & ((semaine + phase) % per_sem == 0)
            revue = np.where(direct, revue_labo[rows, labo], jsem[t] < 6)
            revue &= ~((~direct) & (t - dernier_manquant < 3))
            S = stock_cible(prevision(t))
            ip, ik = np.nonzero(revue & (stock + en_cours < S))
            if len(ip):
                c = colis[ip, ik]
                q = np.ceil((S[ip, ik] - stock[ip, ik] - en_cours[ip, ik]) / c).astype(np.int64) * c
                kg = A[ip, ik]
                pal = palier[ip, ik]
                ug_prev = np.where(pal > 0, q // np.maximum(pal, 1) * ug_par[ip, ik], 0)
                t_arr = nxt[t + delai[ip, ik]]
                assert np.all(t_arr - t < TAMPON)
                en_rupture = rupture[t, kg]
                statut = np.where(en_rupture, STATUT_RUPTURE, STATUT_COMPLETE)
                livre = np.where(en_rupture, 0, q)
                if not det:
                    part = (~en_rupture) & direct[ip, ik] & (rng.random(len(ip)) < 0.015)
                    livre = np.where(part, np.floor(q * rng.uniform(0.3, 0.9, len(ip))).astype(np.int64), livre)
                    statut = np.where(part, STATUT_PARTIELLE, statut)
                ug_livre = np.where(pal > 0, livre // np.maximum(pal, 1) * ug_par[ip, ik], 0)
                en_cours[ip, ik] += q
                np.add.at(buf_attendu, (t_arr % TAMPON, ip, ik), q)
                np.add.at(buf_recu, (t_arr % TAMPON, ip, ik), livre + ug_livre)
                dernier_manquant[ip[en_rupture], ik[en_rupture]] = t
                m_cmd.append({"jour": np.full(len(ip), t), "p": ip, "kg": kg, "fournisseur": fournisseur[ip, ik],
                              "qte": q, "ug_prevue": ug_prev, "livre": livre, "ug_livre": ug_livre,
                              "jour_livraison": t_arr, "statut": statut})
        buf_recu[tb] = 0
        buf_attendu[tb] = 0
        assert stock.min() >= 0, "stock négatif"

        if cal["fin_mois"][t] or t == T - 1:
            sortie.inventaires.append((t, stock.copy()))
            ip, ik = np.nonzero(perdues)
            sortie.perdues_mois.append((t, ip, A[ip, ik], perdues[ip, ik]))
            perdues[:] = 0

    sortie.ventes = _concat(m_ventes, ["jour", "p", "kg", "nb_lignes", "qte"])
    sortie.demarque = _concat(m_dem, ["jour", "p", "kg", "qte", "motif"])
    sortie.commandes = _concat(m_cmd, ["jour", "p", "kg", "fournisseur", "qte", "ug_prevue", "livre", "ug_livre",
                                       "jour_livraison", "statut"])
    sortie.dotations = {"jour": dot_jour, "p": dot_p, "kg": A[dot_p, dot_k] if len(dot_p) else dot_p, "qte": dot_q,
                        "src": np.asarray(dot["src"])[garde][dot_ordre] if len(dot["p"]) else np.empty(0, np.int64)}
    sortie.verite_diffusions = {"base": v_base, "incr": v_incr, "post": v_post, "vendu": v_vendu, "perdu": v_perdu}
    return sortie
