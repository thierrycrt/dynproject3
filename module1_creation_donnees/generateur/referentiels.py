"""Référentiels : fournisseurs, produits, pharmacies, assortiments, emplacements,
conditions commerciales (unités gratuites) et ruptures fournisseurs.

Les noms de marques servent uniquement à rendre les données lisibles :
toutes les valeurs (prix, volumes, ruptures...) sont fictives.
"""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from .config import CODE_PHARMACIE_TEST, Config

# --------------------------------------------------------------------------
# Fournisseurs
# --------------------------------------------------------------------------
LABOS = [
    # code, raison sociale, délai de livraison (jours), marques
    ("FRN01", "Pierre Fabre Dermo-Cosmétique", 4, ["Avène", "Klorane", "Ducray", "A-Derma", "René Furterer", "Elgydium"]),
    ("FRN02", "L'Oréal Cosmétique Active", 3, ["La Roche-Posay", "Vichy", "CeraVe"]),
    ("FRN03", "NAOS", 4, ["Bioderma"]),
    ("FRN04", "Laboratoires Expanscience", 5, ["Mustela"]),
    ("FRN05", "Laboratoire Nuxe", 5, ["Nuxe"]),
    ("FRN06", "Laboratoires Uriage", 5, ["Uriage"]),
    ("FRN07", "Arkopharma", 4, ["Arkopharma"]),
    ("FRN08", "Puressentiel", 6, ["Puressentiel"]),
    ("FRN09", "Thuasne", 7, ["Thuasne"]),
    ("FRN10", "Urgo Healthcare", 4, ["Urgo", "Mercurochrome"]),
    ("FRN11", "Colgate-Palmolive Pharma", 3, ["Elmex", "Meridol"]),
    ("FRN12", "Biocodex", 5, ["Biocodex"]),
    ("FRN13", "Juvamine", 6, ["Juvamine"]),
    ("FRN14", "Perrigo France", 5, ["Insect Ecran", "Physiomer"]),
]
GROSSISTES = [
    ("GRS01", "OCP Répartition", 1),
    ("GRS02", "Alliance Healthcare", 1),
    ("GRS03", "CERP", 1),
]

# --------------------------------------------------------------------------
# Catalogue : catégorie -> (part du catalogue, TVA, prix achat HT min/max,
#                           marques possibles, produits de base, contenances)
# --------------------------------------------------------------------------
CATEGORIES = {
    "Soins visage": (0.17, 20.0, (5, 28), ["Avène", "La Roche-Posay", "Vichy", "CeraVe", "Bioderma", "Nuxe", "Uriage", "Ducray"],
                     ["Crème hydratante", "Sérum anti-âge", "Eau micellaire", "Gel nettoyant", "Crème de nuit", "Masque purifiant",
                      "Contour des yeux", "Crème matifiante", "Lait démaquillant", "Exfoliant doux", "Crème apaisante", "Baume réparateur",
                      "Sérum vitamine C", "Fluide teinté", "Crème anti-imperfections", "Brume hydratante"],
                     ["30 ml", "40 ml", "50 ml", "100 ml", "200 ml", "400 ml"]),
    "Solaire": (0.08, 20.0, (6, 18), ["Avène", "La Roche-Posay", "Bioderma", "Uriage", "Mustela"],
                ["Spray SPF50", "Crème SPF50+ visage", "Lait solaire enfant", "Après-soleil", "Stick lèvres SPF30",
                 "Fluide invisible SPF50", "Huile sèche SPF30", "Brume solaire SPF50", "Gel-crème SPF50+"],
                ["4 g", "40 ml", "50 ml", "150 ml", "200 ml", "300 ml"]),
    "Capillaire": (0.10, 20.0, (4, 16), ["Klorane", "Ducray", "René Furterer", "Vichy"],
                   ["Shampooing antipelliculaire", "Shampooing doux", "Après-shampooing", "Shampooing sec", "Lotion antichute",
                    "Masque cheveux secs", "Sérum fortifiant", "Shampooing anti-poux"],
                   ["50 ml", "100 ml", "150 ml", "200 ml", "400 ml"]),
    "Corps & hygiène": (0.12, 20.0, (3, 14), ["Avène", "La Roche-Posay", "CeraVe", "Bioderma", "Nuxe", "Uriage", "Klorane", "A-Derma"],
                        ["Lait corps", "Huile lavante", "Crème mains", "Déodorant 48h", "Gel douche surgras", "Baume relipidant",
                         "Crème pieds", "Huile prodigieuse", "Savon surgras"],
                        ["50 ml", "100 ml", "200 ml", "400 ml", "500 ml", "1 L"]),
    "Hygiène bucco-dentaire": (0.07, 20.0, (1.5, 7), ["Elgydium", "Elmex", "Meridol"],
                               ["Dentifrice gencives", "Bain de bouche", "Brosse à dents souple", "Fil dentaire", "Dentifrice blancheur",
                                "Brossettes interdentaires", "Dentifrice enfant", "Dentifrice sensibilité"],
                               ["1 unité", "2 unités", "50 ml", "75 ml", "400 ml", "500 ml"]),
    "Bébé": (0.08, 20.0, (3, 12), ["Mustela", "A-Derma", "Klorane", "Uriage", "Bioderma"],
             ["Liniment oléo-calcaire", "Crème change", "Eau nettoyante bébé", "Lait corps bébé", "Gel lavant bébé",
              "Sérum physiologique 40u", "Lingettes bébé", "Crème croûtes de lait"],
             ["50 ml", "100 ml", "200 ml", "400 ml", "500 ml", "lot de 3"]),
    "Compléments alimentaires": (0.12, 5.5, (4, 20), ["Arkopharma", "Biocodex", "Juvamine"],
                                 ["Vitamine C 1000", "Magnésium B6", "Vitamine D3", "Probiotiques", "Oméga 3", "Fer + Vit C",
                                  "Gelée royale", "Multivitamines", "Mélatonine sommeil", "Zinc + Sélénium", "Spiruline", "Collagène"],
                                 ["15 gélules", "30 gélules", "60 gélules", "20 comprimés", "30 sticks", "120 gélules"]),
    "Minceur": (0.04, 5.5, (6, 18), ["Arkopharma", "Juvamine", "Vichy"],
                ["Draineur ananas", "Thé vert capsules", "Crème anti-cellulite", "Brûleur thermo", "Coupe-faim konjac",
                 "Gel jambes légères"],
                ["30 gélules", "60 gélules", "150 ml", "200 ml", "20 ampoules"]),
    "Premiers soins": (0.06, 20.0, (1.5, 9), ["Urgo", "Mercurochrome"],
                       ["Pansements assortis", "Compresses stériles", "Spray antiseptique", "Sparadrap", "Pansements ampoules",
                        "Bande extensible", "Gel arnica", "Pansements seconde peau"],
                       ["10 unités", "20 unités", "30 unités", "50 ml", "100 ml"]),
    "Rhume & hiver": (0.05, 20.0, (2.5, 9), ["Physiomer", "Puressentiel", "Arkopharma", "Juvamine"],
                      ["Spray nasal eau de mer", "Pastilles gorge miel", "Baume pectoral", "Mouchoirs aloe vera",
                       "Inhalation eucalyptus", "Sirop toux sèche (dispositif)", "Stick lèvres réparateur", "Crème mains froid"],
                      ["20 pastilles", "30 ml", "50 ml", "100 ml", "135 ml"]),
    "Allergies": (0.03, 20.0, (3, 11), ["Puressentiel", "Arkopharma", "Physiomer"],
                  ["Spray nasal allergies", "Collyre yeux irrités", "Gélules plantes allergies", "Spray environnement anti-acariens"],
                  ["10 ml", "20 ml", "30 gélules", "150 ml"]),
    "Anti-moustiques": (0.03, 20.0, (3, 10), ["Insect Ecran", "Puressentiel", "Mercurochrome"],
                        ["Spray répulsif peau", "Spray répulsif enfant", "Roll-on après-piqûre", "Bracelet anti-moustiques",
                         "Spray vêtements"],
                        ["1 unité", "15 ml", "50 ml", "75 ml", "100 ml"]),
    "Orthopédie": (0.05, 20.0, (8, 35), ["Thuasne", "Urgo"],
                   ["Chevillère ligamentaire", "Genouillère", "Ceinture lombaire", "Bas de contention", "Attelle poignet",
                    "Collier cervical"],
                   ["taille 1", "taille 2", "taille 3", "taille 4"]),
}

VILLES = [
    ("75011", "Paris", "Île-de-France"), ("75015", "Paris", "Île-de-France"), ("92100", "Boulogne-Billancourt", "Île-de-France"),
    ("93100", "Montreuil", "Île-de-France"), ("78000", "Versailles", "Île-de-France"), ("69003", "Lyon", "Auvergne-Rhône-Alpes"),
    ("38000", "Grenoble", "Auvergne-Rhône-Alpes"), ("63000", "Clermont-Ferrand", "Auvergne-Rhône-Alpes"),
    ("13008", "Marseille", "Provence-Alpes-Côte d'Azur"), ("06000", "Nice", "Provence-Alpes-Côte d'Azur"),
    ("83000", "Toulon", "Provence-Alpes-Côte d'Azur"), ("31000", "Toulouse", "Occitanie"), ("34000", "Montpellier", "Occitanie"),
    ("33000", "Bordeaux", "Nouvelle-Aquitaine"), ("64200", "Biarritz", "Nouvelle-Aquitaine"), ("87000", "Limoges", "Nouvelle-Aquitaine"),
    ("44000", "Nantes", "Pays de la Loire"), ("49000", "Angers", "Pays de la Loire"), ("35000", "Rennes", "Bretagne"),
    ("29200", "Brest", "Bretagne"), ("59000", "Lille", "Hauts-de-France"), ("80000", "Amiens", "Hauts-de-France"),
    ("67000", "Strasbourg", "Grand Est"), ("51100", "Reims", "Grand Est"), ("54000", "Nancy", "Grand Est"),
    ("21000", "Dijon", "Bourgogne-Franche-Comté"), ("25000", "Besançon", "Bourgogne-Franche-Comté"),
    ("37000", "Tours", "Centre-Val de Loire"), ("45000", "Orléans", "Centre-Val de Loire"), ("76000", "Rouen", "Normandie"),
    ("14000", "Caen", "Normandie"), ("20000", "Ajaccio", "Corse"), ("24200", "Sarlat-la-Canéda", "Nouvelle-Aquitaine"),
    ("05000", "Gap", "Provence-Alpes-Côte d'Azur"), ("46000", "Cahors", "Occitanie"), ("23000", "Guéret", "Nouvelle-Aquitaine"),
]
NOMS_PHARMACIE = ["du Centre", "de la Gare", "de la Mairie", "du Marché", "des Halles", "de l'Église", "du Parc", "Saint-Michel",
                  "des Remparts", "du Port", "de la Poste", "Pasteur", "des Écoles", "du Rond-Point", "de la Place", "Victor Hugo",
                  "des Arcades", "du Lac", "Jean Jaurès", "des Tilleuls", "du Soleil", "de l'Avenue", "Centrale", "du Pont"]
TYPOLOGIES = ["centre-ville", "quartier", "centre commercial", "rural"]

# Tailles : probabilité, facteur de volume, surface, (TG min, TG max), vitrines
TAILLES = {
    "petite": (0.35, 0.55, (60, 120), (3, 4), (1, 1)),
    "moyenne": (0.45, 1.00, (120, 250), (4, 6), (1, 2)),
    "grande": (0.20, 2.10, (250, 600), (6, 8), (2, 2)),
}


def _ean13(base12: np.ndarray) -> list[str]:
    """Calcule la clé de contrôle EAN-13 (codes fictifs préfixe 3401)."""
    out = []
    for b in base12:
        s = f"{b:012d}"
        tot = sum(int(c) * (3 if i % 2 else 1) for i, c in enumerate(s))
        out.append(s + str((10 - tot % 10) % 10))
    return out


def fournisseurs() -> pd.DataFrame:
    rows = [(c, n, "LABORATOIRE", d) for c, n, d, _ in LABOS]
    rows += [(c, n, "GROSSISTE", d) for c, n, d in GROSSISTES]
    return pd.DataFrame(rows, columns=["code_fournisseur", "raison_sociale", "type_fournisseur", "delai_livraison_jours"])


def produits(cfg: Config, rng: np.random.Generator) -> pd.DataFrame:
    marque_labo = {m: c for c, _, _, ms in LABOS for m in ms}
    cats = list(CATEGORIES)
    parts = np.array([CATEGORIES[c][0] for c in cats])
    n_cat = np.floor(parts / parts.sum() * cfg.n_produits).astype(int)
    n_cat[0] += cfg.n_produits - n_cat.sum()
    rows = []
    for cat, n in zip(cats, n_cat):
        _, tva, (pmin, pmax), marques, bases, contenances = CATEGORIES[cat]
        combos = [(m, b, c) for m in marques for b in bases for c in contenances]
        idx = rng.choice(len(combos), size=n, replace=len(combos) < n)
        vus: dict[str, int] = {}
        for i in idx:
            m, b, c = combos[i]
            lib = f"{m} {b} {c}"
            if lib in vus:                      # catalogue > combinaisons : variante "lot"
                vus[lib] += 1
                lib = f"{lib} lot de {vus[lib] + 1}"
            else:
                vus[lib] = 0
            rows.append((cat, tva, pmin, pmax, m, lib, c))
    df = pd.DataFrame(rows, columns=["categorie", "taux_tva", "pmin", "pmax", "marque", "libelle", "contenance"])
    df = df.sample(frac=1, random_state=int(rng.integers(1 << 31))).reset_index(drop=True)
    n = len(df)
    df.insert(0, "code_produit", [f"PARA{i + 1:04d}" for i in range(n)])
    df.insert(1, "ean13", _ean13(340100000000 + rng.choice(9_999_999, size=n, replace=False)))
    pa = (df.pmin + (df.pmax - df.pmin) * rng.beta(2, 3, size=n)) * 0.72
    df["prix_achat_ht"] = pa.round(2)
    coef = rng.uniform(1.55, 2.05, size=n)
    ppc = pa * coef * (1 + df.taux_tva / 100)
    df["prix_public_conseille_ttc"] = (np.floor(ppc) + rng.choice([0.5, 0.9, 0.95, 0.99], size=n)).round(2)
    # colisage labo : produits chers -> petit colis
    df["conditionnement"] = np.where(pa > 11, 6, np.where(pa > 4.5, 12, 24))
    df["code_fournisseur_labo"] = df.marque.map(marque_labo)
    # popularité : ventes moyennes / jour dans une pharmacie "moyenne" (longue traîne)
    pop = rng.lognormal(mean=-3.75, sigma=1.05, size=n)
    best = df.libelle.str.contains("Eau micellaire|Dentifrice|Spray nasal|Crème mains|Magnésium|Vitamine D3|Spray SPF50")
    pop = np.where(best, pop * 3, pop)
    df["popularite"] = np.clip(pop, 0.003, 2.5)
    df["date_creation"] = cfg.date_debut - dt.timedelta(days=400)
    return df.drop(columns=["pmin", "pmax"])


def conditions_commerciales(prod: pd.DataFrame, cfg: Config, rng: np.random.Generator) -> pd.DataFrame:
    """Offres d'unités gratuites (UG) des laboratoires : par palier commandé."""
    avec = rng.random(len(prod)) < 0.60
    p = prod[avec]
    palier = p.conditionnement.to_numpy()
    ug = np.maximum(1, palier // rng.choice([4, 6, 12], size=len(p)))
    return pd.DataFrame({
        "code_fournisseur": p.code_fournisseur_labo.to_numpy(),
        "code_produit": p.code_produit.to_numpy(),
        "palier_qte": palier,
        "ug_par_palier": ug,
        "date_debut": cfg.date_debut - dt.timedelta(days=60),
        "date_fin": cfg.date_fin + dt.timedelta(days=60),
    })


def ruptures_fournisseurs(prod: pd.DataFrame, cfg: Config, rng: np.random.Generator) -> pd.DataFrame:
    """Périodes où le laboratoire ne peut pas livrer un produit (tous canaux)."""
    motifs = ["Tension d'approvisionnement matière première", "Incident de production", "Rappel de lot",
              "Changement de formule", "Forte demande nationale"]
    rows = []
    for i, r in prod.iterrows():
        n = rng.choice([0, 1, 2], p=[0.93, 0.06, 0.01])
        for _ in range(n):
            deb = int(rng.integers(0, cfg.n_jours - 10))
            duree = int(rng.integers(7, 61))
            rows.append((r.code_produit, r.code_fournisseur_labo, cfg.date_debut + dt.timedelta(days=deb),
                         min(cfg.date_fin, cfg.date_debut + dt.timedelta(days=deb + duree - 1)),
                         motifs[int(rng.integers(len(motifs)))]))
    df = pd.DataFrame(rows, columns=["code_produit", "code_fournisseur", "date_debut", "date_fin", "motif"])
    df = df.sort_values(["date_debut", "code_produit"]).reset_index(drop=True)
    df.insert(0, "id_rupture", [f"RUP{i + 1:05d}" for i in range(len(df))])
    return df


def pharmacies(cfg: Config, rng: np.random.Generator) -> pd.DataFrame:
    noms_taille = list(TAILLES)
    probas = [TAILLES[t][0] for t in noms_taille]
    rows = []
    if cfg.avec_pharmacie_test:
        rows.append((CODE_PHARMACIE_TEST, "Pharmacie TEST (contrôle)", "00000", "Ville-Test", "Test", "quartier", "moyenne",
                     150, 4, 1, "GRS01", 1.0, 1.0, True))
    for i in range(cfg.n_pharmacies):
        cp, ville, region = VILLES[int(rng.integers(len(VILLES)))]
        taille = noms_taille[int(rng.choice(len(noms_taille), p=probas))]
        _, vol, (smin, smax), (tgmin, tgmax), (vmin, vmax) = TAILLES[taille]
        typo = TYPOLOGIES[int(rng.choice(4, p=[0.35, 0.3, 0.15, 0.2]))]
        tgmin, tgmax = max(tgmin, cfg.tg_min), min(tgmax, cfg.tg_max)
        tgmax = max(tgmin, tgmax)
        indice = {"centre commercial": 0.94, "rural": 1.04}.get(typo, 1.0) * rng.uniform(0.96, 1.04)
        rows.append((f"PH{i + 1:04d}", f"Pharmacie {NOMS_PHARMACIE[int(rng.integers(len(NOMS_PHARMACIE)))]}", cp, ville, region,
                     typo, taille, int(rng.integers(smin, smax + 1)), int(rng.integers(tgmin, tgmax + 1)),
                     int(rng.integers(vmin, vmax + 1)), GROSSISTES[int(rng.integers(3))][0],
                     round(vol * rng.lognormal(0, 0.15), 3), round(indice, 3), False))
    return pd.DataFrame(rows, columns=["code_pharmacie", "nom", "code_postal", "ville", "region", "typologie", "taille",
                                       "surface_m2", "nb_tetes_gondole", "nb_vitrines", "grossiste_principal",
                                       "facteur_volume", "indice_prix", "est_pharmacie_test"])


def emplacements(pharma: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for r in pharma.itertuples():
        for j in range(r.nb_tetes_gondole):
            rows.append((f"{r.code_pharmacie}-TG{j + 1:02d}", r.code_pharmacie, "TETE_GONDOLE", f"Tête de gondole {j + 1}"))
        for j in range(r.nb_vitrines):
            rows.append((f"{r.code_pharmacie}-VIT{j + 1:02d}", r.code_pharmacie, "VITRINE", f"Vitrine {j + 1}"))
    return pd.DataFrame(rows, columns=["id_emplacement", "code_pharmacie", "type_emplacement", "libelle"])


def assortiments(pharma: pd.DataFrame, prod: pd.DataFrame, cfg: Config, rng: np.random.Generator) -> np.ndarray:
    """Matrice (n_pharmacies, n_assortiment) d'indices produits, tirés au hasard
    (pondéré légèrement par la popularité : les best-sellers sont presque partout)."""
    w = np.sqrt(prod.popularite.to_numpy())
    w = w / w.sum()
    out = np.empty((len(pharma), cfg.n_assortiment), dtype=np.int32)
    for i in range(len(pharma)):
        out[i] = np.sort(rng.choice(len(prod), size=cfg.n_assortiment, replace=False, p=w))
    return out
