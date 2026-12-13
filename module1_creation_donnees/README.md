# Module 1 — Création des données raw parapharmacie

Générateur de données de vente de parapharmacie **synthétiques mais réalistes**, organisées par thèmes
comme les exports d'un logiciel de gestion d'officine (LGO), avec un contrôle de cohérence indépendant et des tests.

* 20 pharmacies (+ 1 pharmacie test `PH0000` aux données régulières), 2 000 produits au catalogue,
  1 500 produits tirés au hasard par pharmacie
* 2 ans de données quotidiennes (01/12/2024 → 30/11/2026), fermé le dimanche et les jours fériés
* ventes au ticket, commandes, réceptions, unités gratuites (UG), dotations gratuites, ruptures fournisseurs,
  démarque, inventaires mensuels, journal des mouvements de stock
* 3 à 8 têtes de gondole par pharmacie + vitrines, avec des diffusions promotionnelles **non marquées dans les ventes**
  (analyse contrefactuelle)

## Utilisation (Linux et Windows)

```bash
python -m venv .venv
source .venv/bin/activate            # Windows : .venv\Scripts\activate
pip install -r module1_creation_donnees/requirements.txt

# depuis la racine du dépôt
python -m pytest module1_creation_donnees                                    # 54 tests, ~3 s
python module1_creation_donnees/generate.py --sortie data/raw                # ~1 min, ~330 Mo
python module1_creation_donnees/controle_coherence.py --donnees data/raw     # C01..C11, code retour 0 si cohérent
```

Options utiles : `--anomalies` (voir plus bas), `--pharmacies N`, `--seed N` (même seed = mêmes fichiers), `--debut/--fin AAAA-MM-JJ`,
`--force` (régénère un dossier créé par le script).
Contrôle partiel : `controle_coherence.py --donnees data/raw --pharmacies PH0000,PH0003` ou `--groupe 5`.

## Anomalies réalistes (`--anomalies`)

Un vrai export de logiciel de pharmacie n'est jamais propre. L'option `--anomalies` ajoute des erreurs
pour tester le module 2 (extraction et contrôle) :

| Famille | Exemples |
|---|---|
| Doublons | ligne exportée deux fois ; ticket ré-exporté avec une autre heure ; produit recréé avec le même EAN ; fournisseur, pharmacie ou produit saisis deux fois avec d'autres accents ou majuscules |
| Technique | champ vide, quantité « deux », code EAN faux |
| Métier | retour client (quantité et montant négatifs), quantité négative, date dans le futur, surlivraison, réception vide sans motif, stock négatif, mouvement de stock dans le mauvais sens |
| Référence | produit vendu absent du catalogue |
| Bruit de texte | catégorie, marque ou nom avec espaces, majuscules ou accents différents (à corriger, pas à rejeter) |
| Pièges | produit offert à 0 € (correct : ne doit pas être rejeté) |

Les erreurs sont des **lignes ajoutées** : une fois écartées, on retrouve exactement les données propres.
Chaque anomalie est listée dans `_verite_terrain/anomalies_injectees.csv` avec la règle qui doit la détecter.
`--anomalies 2` double les taux. Avec des anomalies, `controle_coherence.py` signale des écarts : c'est normal,
le nettoyage est le rôle du module 2.

## Arborescence produite

| Dossier | Fichiers | Contenu |
|---|---|---|
| `referentiels/` | `pharmacies`, `produits`, `fournisseurs`, `assortiment`, `tarifs_vente`, `emplacements` | données de base ; prix de vente libres par pharmacie, révisés au 1er janvier |
| `ventes/` | `ventes_entetes_AAAA-MM`, `ventes_lignes_AAAA-MM` | tickets (heure, montant, remise fidélité, paiement) et lignes |
| `achats/` | `commandes_entetes/lignes_AAAA-MM`, `receptions_entetes/lignes_AAAA-MM`, `conditions_commerciales` | commandes directes labo ou grossiste, réceptions avec `qte_ug` et `motif_ecart` |
| `fournisseurs/` | `ruptures_fournisseurs` | périodes où un produit ne peut pas être livré |
| `stock/` | `mouvements_stock_AAAA-MM`, `inventaires_AAAA-MM` | journal RECEPTION / UNITES_GRATUITES / DOTATION_GRATUITE / VENTE / DEMARQUE ; stock de fin de mois (+ stock initial au 30/11/2024) |
| `marketing/` | `campagnes`, `diffusions` | campagnes nationales des labos et diffusions par emplacement (TG / vitrine) |
| `_verite_terrain/` | `uplift_diffusions`, `ventes_perdues_mensuelles` | **réservé à l'évaluation** : uplift réel de chaque diffusion, demande non servie |

Format : CSV UTF-8, séparateur `;`, décimale `,` (comme la v2). Lecture pandas :
`pd.read_csv(f, sep=";", decimal=",")`.

## Règles métier simulées

* **Demande** : popularité produit (longue traîne) × taille de pharmacie × saisonnalité par catégorie
  (solaire l'été, rhume l'hiver…) × jour de semaine × tendance × effet TG ; sur-dispersion (loi binomiale négative).
* **Ventes** limitées au stock : la demande non servie est perdue (visible seulement dans `_verite_terrain`).
* **Réapprovisionnement** « order-up-to » : direct labo 1 fois par semaine ou toutes les 2 semaines, par colis, avec délai
  de 3 à 7 jours ; via le grossiste chaque jour, à l'unité, livré le lendemain. Le pharmacien anticipe ses TG.
* **Unités gratuites** : par palier selon `conditions_commerciales` ; **dotations gratuites** des labos avant certaines campagnes.
* **Ruptures fournisseurs** : ligne reçue à 0 avec `RUPTURE_FOURNISSEUR` ; livraisons partielles occasionnelles.
* **Démarque** : vol, casse, périmés.
* **Têtes de gondole** : uplift réel ×1,1 à ×4,5 (médiane ≈ ×1,75), montée en puissance sur 2 jours, creux de report
  d'achat pendant 7 jours après la diffusion. **Aucune colonne des ventes n'indique la TG** : il faut reconstruire
  le contrefactuel (pharmacies témoins sans la campagne, semaines hors diffusion…) puis comparer à `_verite_terrain`.

## Pharmacie test PH0000

Demande constante (pas d'aléa, pas de saisonnalité), commandes tous les lundis, pas de démarque ni de livraison partielle,
2 lignes par ticket, paiement CB, TG à uplift exact ×2,0 (vitrine ×1,5), dotation de 6 unités chaque trimestre.
Elle sert à vérifier les scripts d'analyse à la main.

## Contrôles de cohérence (`controle_coherence.py`)

C01 équation de stock mensuelle · C02 journal des mouvements = sources · C03 stock jamais négatif ·
C04 réception ↔ ligne de commande · C05 reçu ≤ commandé, dates · C06 commande livrable réceptionnée ·
C07 manquants cohérents avec les ruptures · C08 UG conformes aux conditions · C09 tickets = somme des lignes ·
C10 vente référencée, jour ouvert, prix au tarif · C11 diffusions sans chevauchement.

## Sécurité

Pas d'accès réseau, pas de commande système, pas de `eval`/`pickle` (vérifié par `tests/test_securite.py`).
Écriture confinée au dossier `--sortie`. Un dossier existant n'est vidé qu'avec `--force`, et seulement s'il porte
le marqueur `.dynproject3_dataset`. Dans ce cas, seuls les sous-dossiers créés par le script sont supprimés.

Les marques citées rendent les données lisibles. Les prix, volumes et ruptures sont fictifs.
