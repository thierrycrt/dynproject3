# Phase 0 — Construction des données

Cette phase fabrique des données de parapharmacie **fictives mais réalistes**.
Les fichiers ressemblent aux exports d'un logiciel de pharmacie.
La phase 1 les lira comme une vraie source : on pourra plus tard les remplacer par de vraies données.

Pour comprendre comment les données sont construites : [FONCTIONNEMENT.md](FONCTIONNEMENT.md).

## Ce qui est construit (réglages par défaut)

* 20 pharmacies + 1 pharmacie test `PH0000` ;
* 2 000 produits au catalogue, 1 500 produits par pharmacie ;
* 2 ans de données jour par jour (01/12/2024 → 30/11/2026), fermé le dimanche et les jours fériés ;
* ventes en tickets de caisse, commandes, réceptions, unités gratuites, dotations, ruptures, démarque, inventaires ;
* têtes de gondole et vitrines, avec un effet réel sur les ventes **qui n'apparaît pas dans les tickets**.

## Lancer

Depuis la racine du dépôt, sous Linux ou Windows :

```bash
python -m venv .venv
source .venv/bin/activate                 # Windows : .venv\Scripts\activate
pip install -r phase0_construction_donnees/requirements.txt

python -m pytest phase0_construction_donnees                                       # tests (quelques secondes)
python phase0_construction_donnees/construire_donnees.py --sortie data/brut        # environ 1 à 2 minutes
python phase0_construction_donnees/controler_coherence.py --donnees data/brut      # « Jeu cohérent. »
```

Avec Docker, depuis la racine :

```bash
mkdir data                                   # à créer avant, pour garder vos droits sur le dossier
docker compose build phase0
docker compose run --rm phase0               # écrit dans data/brut
```

Options : `--pharmacies N`, `--produits N`, `--assortiment N`, `--debut` et `--fin` (AAAA-MM-JJ),
`--graine N` (même graine = mêmes fichiers), `--sans-pharmacie-test`, `--remplacer`,
`--erreurs` (voir plus bas).

## Erreurs injectées (`--erreurs`)

Un vrai export n'est jamais propre. `--erreurs` abîme le jeu pour tester la phase 1.
`--erreurs 2` double le nombre d'erreurs. La pharmacie test `PH0000` n'est jamais abîmée.

| Famille | Type d'erreur | Action attendue en phase 1 |
|---|---|---|
| Doublon | ligne de vente exportée deux fois ; ticket ré-exporté avec une autre heure ; produit recréé avec le même EAN ; pharmacie ou fournisseur saisi deux fois avec d'autres majuscules ou accents | REJETER |
| Technique | quantité ou prix vide ; quantité « deux » ; clé EAN fausse | REJETER |
| Bruit de texte | catégorie ou marque avec d'autres majuscules, accents ou espaces ; espaces autour d'un code ; point au lieu de virgule | CORRIGER |
| Métier | date dans le futur ; quantité reçue supérieure à la commande ; stock négatif | REJETER |
| Métier | retour client (quantité et montant négatifs) | ISOLER |
| Référence | produit vendu absent du catalogue | REJETER |
| Piège | produit offert à 0 € | GARDER |

Chaque erreur est notée dans `_verite_terrain/erreurs_injectees.csv`, avec la ligne d'origine et la ligne abîmée.
On peut donc retrouver le jeu propre exactement (c'est vérifié par `tests/test_erreurs.py`).
Les retours, dates futures, produits inconnus et produits offerts ajoutent un ticket : deux lignes au journal (en-tête et ligne).

Sur un jeu avec erreurs, `controler_coherence.py` s'arrête avec le code 2 : le nettoyage est le rôle de la phase 1.

## Fichiers produits

Format : CSV UTF-8, séparateur `;`, décimale `,`. Lecture : `pd.read_csv(fichier, sep=";", decimal=",")`.

| Dossier | Fichiers | Contenu |
|---|---|---|
| `referentiels/` | `pharmacies`, `produits`, `fournisseurs`, `assortiment`, `tarifs_vente`, `emplacements`, `conditions_unites_gratuites` | données de base ; prix libres par pharmacie, revus chaque 1er janvier |
| `ventes/` | `tickets_AAAA-MM`, `lignes_tickets_AAAA-MM`, `manquants_AAAA-MM` | un ticket = heure, montant, remise fidélité, paiement ; ses lignes = produit, quantité, prix ; manquants = unités demandées mais pas servies (stock vide), notées au comptoir |
| `achats/` | `commandes_AAAA-MM`, `lignes_commande_AAAA-MM`, `lignes_reception_AAAA-MM`, `ruptures_fournisseurs` | commandes au laboratoire ou au grossiste ; réceptions avec unités gratuites et motif d'écart |
| `stock/` | `stock_initial`, `inventaires_AAAA-MM`, `demarque`, `dotations_gratuites` | stock de départ, stock de fin de mois, pertes, unités offertes |
| `marketing/` | `campagnes`, `diffusions` | campagnes des laboratoires ; produits exposés par emplacement et par période |
| `_verite_terrain/` | `effet_reel_diffusions`, `demande_perdue_par_mois`, `erreurs_injectees` | **réservé à l'évaluation** des modèles : à ne pas utiliser pour les analyser |

## Règles métier simulées

1. **Demande** : popularité du produit × taille de la pharmacie × saison (solaire l'été, rhume l'hiver)
   × jour de la semaine × tendance annuelle × effet des mises en avant, avec du hasard.
2. **Ventes** : jamais plus que le stock. La demande non servie est perdue.
3. **Commandes** : le pharmacien recommande quand le stock passe sous un stock cible.
   En direct labo (1 fois par semaine ou toutes les 2 semaines, par colis, livré en 3 à 7 jours)
   ou au grossiste (chaque jour, à l'unité, livré le lendemain).
4. **Unités gratuites** : X unités offertes par palier commandé, en direct labo, selon `conditions_unites_gratuites`.
5. **Ruptures** : le laboratoire ne livre pas pendant 1 à 8 semaines. Livraisons partielles occasionnelles.
6. **Démarque** : vol, casse, produits périmés.
7. **Têtes de gondole** : effet entre ×1,1 et ×4,5 (médiane ×1,75), montée en 2 jours,
   puis baisse pendant 7 jours (les clients ont déjà acheté). Vitrine : effet plus faible.

## Pharmacie test PH0000

Pas de hasard, pas de saison, pas de démarque. Deux lignes par ticket, paiement CB.
Effet tête de gondole exactement ×2, vitrine ×1,5. Elle sert à vérifier les analyses à la main.

## Contrôles de cohérence

`controler_coherence.py` relit les fichiers, sans réutiliser le code de la simulation :

| Code | Vérification |
|---|---|
| C01 | stock fin de mois = stock initial + reçu + gratuit + dotations − vendu − démarque |
| C02 | aucun stock négatif |
| C03 | montant d'un ticket = somme de ses lignes |
| C04 | prix vendu = tarif ; pas de vente le dimanche ; produit référencé |
| C05 | reçu ≤ commandé ; réception après la commande ; unités gratuites conformes |
| C06 | pas de chevauchement sur un emplacement |
| C07 | manquants : jour ouvert, produit référencé, total = demande perdue de la vérité terrain |

## Sécurité

* Pas d'accès réseau, pas de commande système, pas d'`eval` ni de `pickle` : vérifié par `tests/test_securite.py`.
* Écriture uniquement dans le dossier `--sortie`, avec des noms de fichiers contrôlés.
* Un dossier rempli n'est vidé qu'avec `--remplacer`, s'il contient `JEU_CONSTRUIT_PAR_PHASE0.txt`.
  Seuls les sous-dossiers créés par le script sont supprimés.
* Dans Docker : utilisateur sans droits d'administrateur, pas de réseau.

## Organisation du code

| Fichier | Rôle |
|---|---|
| `construire_donnees.py` | point d'entrée en ligne de commande |
| `controler_coherence.py` | contrôles indépendants du jeu produit |
| `construction/parametres.py` | réglages et leurs bornes |
| `construction/calendrier.py` | jours fériés, ouverture, saisonnalité |
| `construction/referentiels.py` | fournisseurs, produits, pharmacies, tarifs, unités gratuites, ruptures |
| `construction/mises_en_avant.py` | campagnes, têtes de gondole, vitrines |
| `construction/simulation.py` | boucle jour par jour d'une pharmacie |
| `construction/tickets.py` | découpe des ventes en tickets de caisse |
| `construction/ecriture.py` | écriture sécurisée des CSV |
| `construction/erreurs.py` | injection d'erreurs réalistes et journal |
| `construction/orchestration.py` | enchaînement de toutes les étapes |

Les marques citées rendent les données lisibles. Les prix, volumes et ruptures sont fictifs.
