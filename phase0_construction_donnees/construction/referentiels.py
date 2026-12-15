"""Référentiels : fournisseurs, produits, pharmacies, assortiments, tarifs,
emplacements, conditions d'unités gratuites et ruptures fournisseurs.

Les noms de marques rendent les données lisibles.
Les prix, volumes et ruptures sont fictifs.
"""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from .parametres import CODE_PHARMACIE_TEST, Parametres

# ---------------------------------------------------------------------------
# Fournisseurs
# ---------------------------------------------------------------------------
# Laboratoires : code, raison sociale, délai de livraison en jours, marques.
LABORATOIRES = [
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
# Grossistes : livrent à l'unité, le lendemain.
GROSSISTES = [
    ("GRS01", "OCP Répartition", 1),
    ("GRS02", "Alliance Healthcare", 1),
    ("GRS03", "CERP", 1),
]

# ---------------------------------------------------------------------------
# Catalogue. Pour chaque catégorie :
#   part du catalogue, taux de TVA, prix d'achat HT (min, max),
#   marques, types de produits, contenances.
# ---------------------------------------------------------------------------
CATEGORIES = {
    "Soins visage": (0.17, 20.0, (5, 28), ["Avène", "La Roche-Posay", "Vichy", "CeraVe", "Bioderma", "Nuxe", "Uriage", "Ducray"],
                     ["Crème hydratante", "Sérum anti-âge", "Eau micellaire", "Gel nettoyant", "Crème de nuit", "Masque purifiant",
                      "Contour des yeux", "Crème matifiante", "Lait démaquillant", "Exfoliant doux", "Crème apaisante",
                      "Baume réparateur", "Sérum vitamine C", "Fluide teinté", "Crème anti-imperfections", "Brume hydratante"],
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
                               ["Dentifrice gencives", "Bain de bouche", "Brosse à dents souple", "Fil dentaire",
                                "Dentifrice blancheur", "Brossettes interdentaires", "Dentifrice enfant", "Dentifrice sensibilité"],
                               ["1 unité", "2 unités", "50 ml", "75 ml", "400 ml", "500 ml"]),
    "Bébé": (0.08, 20.0, (3, 12), ["Mustela", "A-Derma", "Klorane", "Uriage", "Bioderma"],
             ["Liniment oléo-calcaire", "Crème change", "Eau nettoyante bébé", "Lait corps bébé", "Gel lavant bébé",
              "Sérum physiologique 40u", "Lingettes bébé", "Crème croûtes de lait"],
             ["50 ml", "100 ml", "200 ml", "400 ml", "500 ml", "lot de 3"]),
    "Compléments alimentaires": (0.12, 5.5, (4, 20), ["Arkopharma", "Biocodex", "Juvamine"],
                                 ["Vitamine C 1000", "Magnésium B6", "Vitamine D3", "Probiotiques", "Oméga 3", "Fer + Vit C",
                                  "Gelée royale", "Multivitamines", "Mélatonine sommeil", "Zinc + Sélénium", "Spiruline",
                                  "Collagène"],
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
                  ["Spray nasal allergies", "Collyre yeux irrités", "Gélules plantes allergies",
                   "Spray environnement anti-acariens"],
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

# Gros vendeurs : 20 % du catalogue, soit environ 300 produits par pharmacie.
PART_GROS_VENDEURS = 0.20
# Fourchette des ventes moyennes d'un gros vendeur, en unités par semaine et par pharmacie.
VENTES_SEMAINE_MINIMUM = 3.0
VENTES_SEMAINE_MAXIMUM = 7.0
# Les petits vendeurs restent sous ce plafond.
PLAFOND_SEMAINE_PETITS_VENDEURS = 2.5
# Conversion « 1 unité par semaine » -> lignes de vente par jour.
# Une semaine pèse 6,1 jours (lundi à samedi, samedi plus fort).
# Un client prend en moyenne 1,12 unité par ligne.
LIGNES_JOUR_POUR_UNE_UNITE_SEMAINE = 1 / (6.1 * 1.12)

# Produits vendus plus souvent que les autres (best-sellers).
MOTS_BEST_SELLERS = "Eau micellaire|Dentifrice|Spray nasal|Crème mains|Magnésium|Vitamine D3|Spray SPF50"

VILLES = [
    ("75011", "Paris", "Île-de-France"), ("75015", "Paris", "Île-de-France"), ("92100", "Boulogne-Billancourt", "Île-de-France"),
    ("93100", "Montreuil", "Île-de-France"), ("78000", "Versailles", "Île-de-France"), ("69003", "Lyon", "Auvergne-Rhône-Alpes"),
    ("38000", "Grenoble", "Auvergne-Rhône-Alpes"), ("63000", "Clermont-Ferrand", "Auvergne-Rhône-Alpes"),
    ("13008", "Marseille", "Provence-Alpes-Côte d'Azur"), ("06000", "Nice", "Provence-Alpes-Côte d'Azur"),
    ("31000", "Toulouse", "Occitanie"), ("34000", "Montpellier", "Occitanie"), ("33000", "Bordeaux", "Nouvelle-Aquitaine"),
    ("64200", "Biarritz", "Nouvelle-Aquitaine"), ("44000", "Nantes", "Pays de la Loire"), ("35000", "Rennes", "Bretagne"),
    ("29200", "Brest", "Bretagne"), ("59000", "Lille", "Hauts-de-France"), ("67000", "Strasbourg", "Grand Est"),
    ("51100", "Reims", "Grand Est"), ("21000", "Dijon", "Bourgogne-Franche-Comté"), ("37000", "Tours", "Centre-Val de Loire"),
    ("76000", "Rouen", "Normandie"), ("14000", "Caen", "Normandie"), ("20000", "Ajaccio", "Corse"),
    ("24200", "Sarlat-la-Canéda", "Nouvelle-Aquitaine"), ("05000", "Gap", "Provence-Alpes-Côte d'Azur"),
    ("46000", "Cahors", "Occitanie"),
]
NOMS_PHARMACIE = ["du Centre", "de la Gare", "de la Mairie", "du Marché", "des Halles", "de l'Église", "du Parc",
                  "Saint-Michel", "des Remparts", "du Port", "de la Poste", "Pasteur", "des Écoles", "du Rond-Point",
                  "de la Place", "Victor Hugo", "des Arcades", "du Lac", "Jean Jaurès", "des Tilleuls"]
TYPOLOGIES = ["centre-ville", "quartier", "centre commercial", "rural"]
PROBABILITES_TYPOLOGIE = [0.35, 0.30, 0.15, 0.20]

# Tailles : probabilité, facteur de volume, surface m² (min, max),
#           têtes de gondole (min, max), vitrines (min, max).
TAILLES = {
    "petite": (0.35, 0.55, (60, 120), (3, 4), (1, 1)),
    "moyenne": (0.45, 1.00, (120, 250), (4, 6), (1, 2)),
    "grande": (0.20, 2.10, (250, 600), (6, 8), (2, 2)),
}


def calculer_ean13(debuts_de_code: np.ndarray) -> list[str]:
    """Ajoute la clé de contrôle à des codes de 12 chiffres."""
    codes_complets = []
    for debut in debuts_de_code:
        texte = f"{int(debut):012d}"
        somme = sum(int(chiffre) * (3 if position % 2 else 1) for position, chiffre in enumerate(texte))
        codes_complets.append(texte + str((10 - somme % 10) % 10))
    return codes_complets


def construire_fournisseurs() -> pd.DataFrame:
    """Table des laboratoires et des grossistes."""
    lignes = [(code, nom, "LABORATOIRE", delai) for code, nom, delai, _marques in LABORATOIRES]
    lignes += [(code, nom, "GROSSISTE", delai) for code, nom, delai in GROSSISTES]
    return pd.DataFrame(lignes, columns=["code_fournisseur", "raison_sociale", "type_fournisseur", "delai_livraison_jours"])


def construire_produits(parametres: Parametres, aleatoire: np.random.Generator) -> pd.DataFrame:
    """Catalogue : un produit = une marque + un type + une contenance."""
    laboratoire_de_la_marque = {marque: code for code, _nom, _delai, marques in LABORATOIRES for marque in marques}
    noms_categories = list(CATEGORIES)
    parts = np.array([CATEGORIES[categorie][0] for categorie in noms_categories])
    produits_par_categorie = np.floor(parts / parts.sum() * parametres.nombre_produits_catalogue).astype(int)
    # Le reste de l'arrondi va dans la première catégorie.
    produits_par_categorie[0] += parametres.nombre_produits_catalogue - produits_par_categorie.sum()

    lignes = []
    for categorie, nombre in zip(noms_categories, produits_par_categorie):
        _part, taux_tva, (prix_min, prix_max), marques, types_produit, contenances = CATEGORIES[categorie]
        combinaisons = [(marque, type_produit, contenance)
                        for marque in marques for type_produit in types_produit for contenance in contenances]
        tirages = aleatoire.choice(len(combinaisons), size=nombre, replace=len(combinaisons) < nombre)
        libelles_deja_vus: dict[str, int] = {}
        for numero in tirages:
            marque, type_produit, contenance = combinaisons[numero]
            libelle = f"{marque} {type_produit} {contenance}"
            # Si le libellé existe déjà, on crée une variante « lot ».
            if libelle in libelles_deja_vus:
                libelles_deja_vus[libelle] += 1
                libelle = f"{libelle} lot de {libelles_deja_vus[libelle] + 1}"
            else:
                libelles_deja_vus[libelle] = 0
            lignes.append((categorie, taux_tva, prix_min, prix_max, marque, libelle, contenance))

    produits = pd.DataFrame(lignes, columns=["categorie", "taux_tva", "prix_min", "prix_max", "marque", "libelle", "contenance"])
    produits = produits.sample(frac=1, random_state=int(aleatoire.integers(2**31))).reset_index(drop=True)
    nombre_produits = len(produits)
    produits.insert(0, "code_produit", [f"PARA{numero + 1:04d}" for numero in range(nombre_produits)])
    # Codes EAN fictifs commençant par 3401.
    debuts = 340100000000 + aleatoire.choice(9_999_999, size=nombre_produits, replace=False)
    produits.insert(1, "code_ean13", calculer_ean13(debuts))

    prix_achat = (produits.prix_min + (produits.prix_max - produits.prix_min) * aleatoire.beta(2, 3, nombre_produits)) * 0.72
    produits["prix_achat_ht"] = prix_achat.round(2)
    coefficient = aleatoire.uniform(1.55, 2.05, nombre_produits)
    prix_conseille = prix_achat * coefficient * (1 + produits.taux_tva / 100)
    # Prix « psychologiques » : 12,90 ; 12,99...
    centimes = aleatoire.choice([0.5, 0.9, 0.95, 0.99], size=nombre_produits)
    produits["prix_public_conseille_ttc"] = (np.floor(prix_conseille) + centimes).round(2)
    # Colis du laboratoire : plus le produit est cher, plus le colis est petit.
    produits["unites_par_colis"] = np.where(prix_achat > 11, 6, np.where(prix_achat > 4.5, 12, 24))
    produits["code_laboratoire"] = produits.marque.map(laboratoire_de_la_marque)
    # Popularité des petits vendeurs : la loi log-normale donne beaucoup de produits à moins d'1 vente par semaine.
    # Elle reste sous 3 ventes par semaine.
    popularite = aleatoire.lognormal(mean=-3.75, sigma=1.05, size=nombre_produits)
    plafond_petits_vendeurs = PLAFOND_SEMAINE_PETITS_VENDEURS * LIGNES_JOUR_POUR_UNE_UNITE_SEMAINE
    ventes_moyennes_jour = np.clip(popularite, 0.003, plafond_petits_vendeurs)
    # Gros vendeurs : les best-sellers d'abord, puis les produits les plus populaires.
    est_best_seller = produits.libelle.str.contains(MOTS_BEST_SELLERS).to_numpy()
    nombre_gros_vendeurs = round(nombre_produits * PART_GROS_VENDEURS)
    ordre_de_popularite = np.lexsort((-popularite, ~est_best_seller))
    positions_gros_vendeurs = ordre_de_popularite[:nombre_gros_vendeurs]
    # Chaque gros vendeur vise entre 3 et 7 unités par semaine (avant saisons et mises en avant).
    ventes_semaine_visees = aleatoire.uniform(VENTES_SEMAINE_MINIMUM, VENTES_SEMAINE_MAXIMUM, nombre_gros_vendeurs)
    ventes_moyennes_jour[positions_gros_vendeurs] = ventes_semaine_visees * LIGNES_JOUR_POUR_UNE_UNITE_SEMAINE
    # La simulation travaille en lignes de vente par jour ouvert.
    produits["ventes_moyennes_jour"] = ventes_moyennes_jour.round(5)
    produits["date_creation"] = parametres.date_debut - dt.timedelta(days=400)
    return produits.drop(columns=["prix_min", "prix_max"])


def construire_pharmacies(parametres: Parametres, aleatoire: np.random.Generator) -> pd.DataFrame:
    """Une ligne par pharmacie, avec sa taille et son nombre d'emplacements."""
    noms_tailles = list(TAILLES)
    probabilites_taille = [TAILLES[taille][0] for taille in noms_tailles]
    lignes = []
    if parametres.avec_pharmacie_test:
        lignes.append((CODE_PHARMACIE_TEST, "Pharmacie TEST (contrôle)", "00000", "Ville-Test", "Test", "quartier",
                       "moyenne", 150, 4, 1, "GRS01", 1.0, 1.0, True))
    for numero in range(parametres.nombre_pharmacies):
        code_postal, ville, region = VILLES[int(aleatoire.integers(len(VILLES)))]
        taille = noms_tailles[int(aleatoire.choice(len(noms_tailles), p=probabilites_taille))]
        _proba, volume, (surface_min, surface_max), (tg_min, tg_max), (vitrine_min, vitrine_max) = TAILLES[taille]
        typologie = TYPOLOGIES[int(aleatoire.choice(len(TYPOLOGIES), p=PROBABILITES_TYPOLOGIE))]
        # Les centres commerciaux vendent un peu moins cher, les pharmacies rurales un peu plus.
        indice_prix = {"centre commercial": 0.94, "rural": 1.04}.get(typologie, 1.0) * aleatoire.uniform(0.96, 1.04)
        lignes.append((
            f"PH{numero + 1:04d}",
            f"Pharmacie {NOMS_PHARMACIE[int(aleatoire.integers(len(NOMS_PHARMACIE)))]}",
            code_postal, ville, region, typologie, taille,
            int(aleatoire.integers(surface_min, surface_max + 1)),
            int(aleatoire.integers(tg_min, tg_max + 1)),
            int(aleatoire.integers(vitrine_min, vitrine_max + 1)),
            GROSSISTES[int(aleatoire.integers(len(GROSSISTES)))][0],
            round(volume * aleatoire.lognormal(0, 0.15), 3),
            round(indice_prix, 3),
            False,
        ))
    return pd.DataFrame(lignes, columns=[
        "code_pharmacie", "nom_pharmacie", "code_postal", "ville", "region", "typologie", "taille", "surface_m2",
        "nombre_tetes_de_gondole", "nombre_vitrines", "code_grossiste_principal", "facteur_volume", "indice_prix",
        "est_pharmacie_test"])


def construire_emplacements(pharmacies: pd.DataFrame) -> pd.DataFrame:
    """Têtes de gondole et vitrines de chaque pharmacie."""
    lignes = []
    for pharmacie in pharmacies.itertuples():
        for numero in range(1, pharmacie.nombre_tetes_de_gondole + 1):
            lignes.append((f"{pharmacie.code_pharmacie}-TG{numero:02d}", pharmacie.code_pharmacie, "TETE_DE_GONDOLE",
                           f"Tête de gondole {numero}"))
        for numero in range(1, pharmacie.nombre_vitrines + 1):
            lignes.append((f"{pharmacie.code_pharmacie}-VIT{numero:02d}", pharmacie.code_pharmacie, "VITRINE",
                           f"Vitrine {numero}"))
    return pd.DataFrame(lignes, columns=["code_emplacement", "code_pharmacie", "type_emplacement", "libelle_emplacement"])


def choisir_assortiments(nombre_pharmacies: int, produits: pd.DataFrame, parametres: Parametres,
                         aleatoire: np.random.Generator) -> list[np.ndarray]:
    """Pour chaque pharmacie : les positions des produits référencés, triées.

    Le tirage favorise les produits populaires : les best-sellers sont presque partout.
    """
    poids = np.sqrt(produits.ventes_moyennes_jour.to_numpy())
    poids = poids / poids.sum()
    assortiments = []
    for _numero in range(nombre_pharmacies):
        positions = aleatoire.choice(len(produits), size=parametres.nombre_produits_par_pharmacie, replace=False, p=poids)
        assortiments.append(np.sort(positions))
    return assortiments


def construire_tarifs(pharmacies: pd.DataFrame, produits: pd.DataFrame, assortiments: list[np.ndarray],
                      annees: list[int], aleatoire: np.random.Generator) -> pd.DataFrame:
    """Prix de vente TTC libres, par pharmacie et par produit, revus chaque 1er janvier."""
    morceaux = []
    for pharmacie, positions in zip(pharmacies.itertuples(), assortiments):
        prix_conseille = produits.prix_public_conseille_ttc.to_numpy()[positions]
        if pharmacie.est_pharmacie_test:
            ecart_produit = np.ones(len(positions))
        else:
            ecart_produit = aleatoire.uniform(0.95, 1.05, len(positions))
        prix_courant = prix_conseille * pharmacie.indice_prix * ecart_produit
        for rang_annee, annee in enumerate(annees):
            if rang_annee > 0 and not pharmacie.est_pharmacie_test:
                # Hausse annuelle de 1 à 3 %.
                prix_courant = prix_courant * aleatoire.uniform(1.01, 1.03, len(positions))
            morceaux.append(pd.DataFrame({
                "code_pharmacie": pharmacie.code_pharmacie,
                "code_produit": produits.code_produit.to_numpy()[positions],
                "annee": annee,
                "prix_vente_ttc": np.round(prix_courant, 2),
            }))
    return pd.concat(morceaux, ignore_index=True)


def construire_conditions_unites_gratuites(produits: pd.DataFrame, parametres: Parametres,
                                           aleatoire: np.random.Generator) -> pd.DataFrame:
    """Offres des laboratoires : X unités gratuites par palier commandé.

    Environ 60 % des produits ont une offre. Elle ne vaut qu'en commande directe.
    """
    avec_offre = aleatoire.random(len(produits)) < 0.60
    produits_avec_offre = produits[avec_offre]
    palier = produits_avec_offre.unites_par_colis.to_numpy()
    unites_gratuites = np.maximum(1, palier // aleatoire.choice([4, 6, 12], size=len(produits_avec_offre)))
    return pd.DataFrame({
        "code_fournisseur": produits_avec_offre.code_laboratoire.to_numpy(),
        "code_produit": produits_avec_offre.code_produit.to_numpy(),
        "quantite_palier": palier,
        "unites_gratuites_par_palier": unites_gratuites,
        "date_debut_validite": parametres.date_debut - dt.timedelta(days=60),
        "date_fin_validite": parametres.date_fin + dt.timedelta(days=60),
    })


def construire_ruptures_fournisseurs(produits: pd.DataFrame, parametres: Parametres,
                                     aleatoire: np.random.Generator) -> pd.DataFrame:
    """Périodes où le laboratoire ne peut pas livrer un produit."""
    motifs = ["Tension d'approvisionnement matière première", "Incident de production", "Rappel de lot",
              "Changement de formule", "Forte demande nationale"]
    lignes = []
    for produit in produits.itertuples():
        nombre_ruptures = aleatoire.choice([0, 1, 2], p=[0.93, 0.06, 0.01])
        for _rupture in range(nombre_ruptures):
            jour_debut = int(aleatoire.integers(0, parametres.nombre_jours - 10))
            duree_jours = int(aleatoire.integers(7, 61))
            date_debut = parametres.date_debut + dt.timedelta(days=jour_debut)
            date_fin = min(parametres.date_fin, date_debut + dt.timedelta(days=duree_jours - 1))
            lignes.append((produit.code_produit, produit.code_laboratoire, date_debut, date_fin,
                           motifs[int(aleatoire.integers(len(motifs)))]))
    ruptures = pd.DataFrame(lignes, columns=["code_produit", "code_fournisseur", "date_debut", "date_fin", "motif"])
    ruptures = ruptures.sort_values(["date_debut", "code_produit"]).reset_index(drop=True)
    ruptures.insert(0, "code_rupture", [f"RUP{numero + 1:05d}" for numero in range(len(ruptures))])
    return ruptures
