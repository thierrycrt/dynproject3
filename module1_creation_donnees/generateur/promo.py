"""Diffusions promotionnelles en têtes de gondole (TG) et en vitrine.

Une diffusion = un produit exposé sur un emplacement pendant N semaines
(du lundi au dimanche). Les ventes réalisées pendant une diffusion NE SONT
PAS marquées dans les tickets : l'effet n'est visible que par le volume,
d'où le besoin d'une analyse contrefactuelle.

La « vérité terrain » (uplift réel de chaque diffusion) est rangée à part
dans _verite_terrain/ et ne doit servir qu'à évaluer les modèles.
"""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from .calendrier import facteur_saison
from .config import CODE_PHARMACIE_TEST, Config

# Catégories propices à l'achat d'impulsion : uplift TG plus fort
BONUS_IMPULSION = {"Solaire": 1.15, "Hygiène bucco-dentaire": 1.1, "Anti-moustiques": 1.15, "Minceur": 1.1,
                   "Orthopédie": 0.8, "Compléments alimentaires": 1.0}
UPLIFT_TEST_TG = 2.0
UPLIFT_TEST_VITRINE = 1.5


def _lundis(cfg: Config) -> list[int]:
    """Indices de jours (depuis date_debut) des lundis de la période."""
    d0 = cfg.date_debut
    premier = (7 - d0.weekday()) % 7
    return list(range(premier, cfg.n_jours, 7))


def campagnes(prod: pd.DataFrame, cfg: Config, rng: np.random.Generator) -> pd.DataFrame:
    """Campagnes nationales des laboratoires (mêmes dates pour toutes les pharmacies participantes)."""
    cats = prod.categorie.unique()
    rows = []
    for j in _lundis(cfg):
        if rng.random() > 0.55:
            continue
        jour_an = np.array([(cfg.date_debut + dt.timedelta(days=j + 14)).timetuple().tm_yday])
        w = np.array([facteur_saison(c, jour_an)[0] ** 2 for c in cats])
        cat = cats[int(rng.choice(len(cats), p=w / w.sum()))]
        sous = prod[prod.categorie == cat]
        marque = sous.marque.value_counts().index[int(rng.integers(min(4, sous.marque.nunique())))]
        cand = sous[sous.marque == marque].nlargest(8, "popularite")
        n = int(min(len(cand), rng.integers(2, 6)))
        choisis = cand.sample(n, random_state=int(rng.integers(1 << 31)))
        nb_sem = int(rng.integers(2, 5))
        d = cfg.date_debut + dt.timedelta(days=j)
        rows.append((d, nb_sem, cat, marque, choisis.code_produit.tolist()))
    df = pd.DataFrame(rows, columns=["date_debut", "nb_semaines", "categorie", "marque", "produits"])
    df.insert(0, "id_campagne", [f"CAMP{i + 1:03d}" for i in range(len(df))])
    df["libelle"] = [f"{r.marque} - {r.categorie} {r.date_debut:%m/%Y}" for r in df.itertuples()]
    df["date_fin"] = [r.date_debut + dt.timedelta(days=7 * r.nb_semaines - 1) for r in df.itertuples()]
    return df


def diffusions_pharmacie(code_ph: str, taille: str, emps: pd.DataFrame, assort_idx: np.ndarray,
                         prod: pd.DataFrame, camp: pd.DataFrame, cfg: Config,
                         rng: np.random.Generator) -> tuple[list, list]:
    """Planning des diffusions d'une pharmacie. Retourne (diffusions, dotations)."""
    lundis = _lundis(cfg)
    codes = prod.code_produit.to_numpy()
    cats = prod.categorie.to_numpy()
    pop = prod.popularite.to_numpy()
    colis = prod.conditionnement.to_numpy()
    idx_par_code = {c: i for i, c in enumerate(codes)}
    dans_assort = np.zeros(len(prod), bool)
    dans_assort[assort_idx] = True
    diffs, dots = [], []
    n = 0

    if code_ph == CODE_PHARMACIE_TEST:
        # planning régulier : TG k change toutes les 2 semaines, vitrine toutes les 4 semaines
        top = assort_idx[np.argsort(-pop[assort_idx])][:120]
        for e in emps.itertuples():
            tg = e.type_emplacement == "TETE_GONDOLE"
            pas = 2 if tg else 4
            num = int(e.id_emplacement[-2:])
            for s in range(num % pas, len(lundis) - pas + 1, pas):
                k = int(top[(s * 7 + num * 13) % len(top)])
                j0 = lundis[s]
                n += 1
                diffs.append((f"DIF-{code_ph}-{n:05d}", code_ph, e.id_emplacement, e.type_emplacement, codes[k], j0,
                              j0 + 7 * pas - 1, pas, "", UPLIFT_TEST_TG if tg else UPLIFT_TEST_VITRINE))
                if tg and s % 13 == 0:      # dotation gratuite trimestrielle connue
                    dots.append((code_ph, codes[k], max(0, j0 - 3), 6, ""))
        return diffs, dots

    p_camp = {"petite": 0.2, "moyenne": 0.3, "grande": 0.45}[taille]
    libre = {e: 0 for e in emps.id_emplacement}       # 1er jour libre par emplacement
    type_emp = dict(zip(emps.id_emplacement, emps.type_emplacement))
    camp_par_jour: dict[int, list] = {}
    for c in camp.itertuples():
        camp_par_jour.setdefault((c.date_debut - cfg.date_debut).days, []).append(c)

    def _uplift(k: int, tg: bool, en_campagne: bool) -> float:
        if tg:
            u = np.exp(rng.normal(np.log(1.75), 0.30)) * BONUS_IMPULSION.get(cats[k], 1.0)
            u *= 1.15 if en_campagne else 1.0
            return float(np.clip(u, 1.1, 4.5))
        return float(np.clip(np.exp(rng.normal(np.log(1.25), 0.12)), 1.05, 2.0))

    liste_cats = list(dict.fromkeys(cats))
    cat_idx_assort = np.array([liste_cats.index(c) for c in cats[assort_idx]])
    pop_assort = pop[assort_idx]

    for j0 in lundis:
        # 1) campagnes nationales qui démarrent cette semaine
        for c in camp_par_jour.get(j0, []):
            ks = [idx_par_code[x] for x in c.produits if dans_assort[idx_par_code[x]]]
            if not ks or rng.random() > p_camp:
                continue
            libres = [e for e, d in libre.items() if d <= j0]
            tgs = [e for e in libres if type_emp[e] == "TETE_GONDOLE"]
            if not tgs:
                continue
            emp_list = [tgs[0]]
            vits = [e for e in libres if type_emp[e] == "VITRINE"]
            if vits and rng.random() < 0.4:
                emp_list.append(vits[0])
            j1 = min(j0 + 7 * c.nb_semaines - 1, cfg.n_jours - 1)
            for e in emp_list:
                libre[e] = j1 + 1
                for k in ks:
                    n += 1
                    diffs.append((f"DIF-{code_ph}-{n:05d}", code_ph, e, type_emp[e], codes[k], j0, j1, c.nb_semaines,
                                  c.id_campagne, _uplift(k, type_emp[e] == "TETE_GONDOLE", True)))
            if rng.random() < 0.5:     # dotation gratuite du labo avant le lancement
                for k in ks:
                    dots.append((code_ph, codes[k], max(0, j0 - int(rng.integers(2, 7))), int(max(2, colis[k] // 4)),
                                 c.id_campagne))
        # 2) choix locaux du pharmacien sur les emplacements encore libres
        jour_an = np.array([(cfg.date_debut + dt.timedelta(days=j0 + 7)).timetuple().tm_yday])
        fac_cat = np.array([facteur_saison(c, jour_an)[0] for c in liste_cats])
        w = pop_assort * fac_cat[cat_idx_assort] ** 2
        for e, d in libre.items():
            if d > j0 or rng.random() > (0.55 if type_emp[e] == "TETE_GONDOLE" else 0.35):
                continue
            tg = type_emp[e] == "TETE_GONDOLE"
            nb_prod = int(rng.integers(1, 4)) if tg else int(rng.integers(1, 3))
            ks = rng.choice(assort_idx, size=nb_prod, replace=False, p=w / w.sum())
            nb_sem = int(rng.integers(1, 4)) if tg else int(rng.integers(2, 7))
            j1 = min(j0 + 7 * nb_sem - 1, cfg.n_jours - 1)
            libre[e] = j1 + 1
            for k in ks:
                n += 1
                diffs.append((f"DIF-{code_ph}-{n:05d}", code_ph, e, type_emp[e], codes[k], j0, j1, nb_sem, "",
                              _uplift(int(k), tg, False)))
    return diffs, dots


COLS_DIFF = ["id_diffusion", "code_pharmacie", "id_emplacement", "type_emplacement", "code_produit", "jour_debut",
             "jour_fin", "nb_semaines", "id_campagne", "uplift_reel"]
COLS_DOT = ["code_pharmacie", "code_produit", "jour", "quantite", "id_campagne"]
