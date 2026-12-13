# Module 2 — Extraction et contrôle (DuckDB)

Charge les CSV raw du module 1 dans une base **DuckDB** (un seul fichier, sans serveur), en trois temps :

1. **Copie brute**, jamais modifiée. Chaque fichier est copié tel quel, tout en texte, avec son nom et ses numéros de ligne, dans le schéma `brut`. L'empreinte SHA-256 de chaque fichier est notée dans `sources`.
2. **Contrôles**. Les règles sont appliquées dans l'ordre et une ligne refusée part dans `quarantaine` avec son motif. Rien n'est jeté.
3. **Rapport qualité** : `rapport_qualite.html`, avec par exemple « 0,46 % de lignes rejetées, dont 91 % pour doublons ».

## Utilisation (depuis la racine du dépôt)

```bash
pip install -r module2_stockage/requirements.txt
python module1_creation_donnees/generate.py --sortie data/raw --anomalies            # données avec erreurs réalistes
python module2_stockage/charger.py --donnees data/raw --base data/dynproject3.duckdb  # ~75 s pour 20 pharmacies
python -m pytest module2_stockage                                                    # 63 tests, ~25 s
```

| Option | Effet |
|---|---|
| `--force` | reconstruit une base existante |
| `--rejouer` | refait les contrôles à partir de la copie brute, sans relire les CSV (après avoir changé une règle) |
| `--verifier-seulement` | relance les contrôles d'intégrité S01 à S09 |
| `--date-extraction AAAA-MM-JJ` | date de référence pour détecter les dates futures (par défaut : aujourd'hui) |
| `--rapport-qualite fichier.html` | emplacement du rapport (par défaut : à côté de la base) |

## Ordre des contrôles (`stockage/regles.py`)

Une ligne ne reçoit qu'un seul motif : celui de la première règle en échec.

| Famille | Règles |
|---|---|
| STRUCTURE | ligne illisible (mauvais nombre de colonnes) |
| DOUBLON | ligne identique exportée deux fois |
| TECHNIQUE | champ obligatoire vide ; format invalide (nombre, date) ; code EAN-13 faux |
| DOUBLON | même identifiant (n° de ticket, n° de commande + ligne…), **puis** même identifiant métier (EAN), **puis** même texte normalisé |
| METIER | quantité négative : **retour client** si le montant est aussi négatif, **erreur de saisie** sinon ; quantité nulle ; date future ; stock négatif ; surlivraison ; réception vide sans motif ; sens de mouvement incohérent ; montant ≠ quantité × prix − remise |
| REFERENCE | produit absent du catalogue ; produit non référencé dans la pharmacie ; ticket, commande ou réception absents ou rejetés |

**Normalisation du texte.** Avant de comparer deux textes, on supprime les accents, les majuscules, les espaces en trop et la ponctuation. Ainsi « Crème  Hydratante » et « creme-hydratante » donnent le même texte. Les identifiants métier (EAN, numéros) sont toujours comparés en premier.

**Corrections sans rejet.** Une valeur juste mais mal écrite est corrigée, pas rejetée, et notée dans `journal_corrections`. Cela concerne les espaces, l'apostrophe typographique et les variantes de catégorie ou de marque, ramenées à l'écriture la plus fréquente.

**Faux positifs évités.**
- Une vente à 0 € (produit offert) est acceptée si le calcul du montant est juste.
- Une dotation gratuite (unités gratuites sans quantité facturée) est acceptée.
- Un manquant avec le motif « rupture » est accepté.
- Une date de livraison prévue dans le futur est acceptée.

## Contenu de la base

| Schéma / table | Rôle |
|---|---|
| `brut.*` | copie fidèle des fichiers (texte), avec `_fichier` et `_ligne` |
| tables principales | données contrôlées (ventes, achats, stock, référentiels, marketing) |
| `quarantaine` | lignes refusées : fichier, ligne, clé, famille, règle, motif, ligne brute |
| `journal_corrections` | valeur avant / après pour chaque correction |
| `sources` | fichiers lus : nombre de lignes, taille, SHA-256 |
| `verite.*` | vérité terrain du générateur : **réservée à l'évaluation** |
| vues `v_*` | vues analytiques (modules 3 à 5) et vues qualité (`v_qualite_*`) |

## Contrôles d'intégrité (S01 à S09)

| Code | Vérification |
|---|---|
| S01 | bilan de stock équilibré (stock début + entrées − sorties = stock fin) |
| S02 | stock jamais négatif, jour par jour |
| S03 | ticket = somme de ses lignes |
| S04 | toute commande livrable a sa réception |
| S05 | aucune vente un dimanche |
| S06 | journal de stock = ventes |
| S07 | aucune vente d'un produit non référencé |
| S08 | **rien n'est perdu** : reçues = acceptées + quarantaine |
| S09 | copie brute complète |

## Ce que prouvent les tests

- **Jeu propre** : 0 rejet et 0 correction, donc aucun faux positif.
- **Jeu avec anomalies** : chaque anomalie injectée est retrouvée en quarantaine avec le motif attendu. Les pièges sont acceptés, et les données nettoyées sont identiques au jeu propre.
- **Copie brute** : elle est identique aux fichiers, octet par octet (SHA-256), et le rejeu ne la modifie pas.
- **Sécurité** : la base n'est jamais écrasée sans `--force`. Le SQL est paramétré, ce que vérifie un test avec un dossier nommé `l'essai; DROP TABLE produits; --`. Il n'y a ni réseau, ni commande système, ni `eval`, et aucune variable d'une seule lettre.
