# Module 2 — Stockage DuckDB

Charge les CSV raw du module 1 dans une base **DuckDB** (un seul fichier, sans serveur), avec un schéma
contraint (clés primaires, clés étrangères, CHECK), des vues analytiques et des contrôles d'intégrité en SQL.

Pourquoi DuckDB plutôt que SQLite (v2) : la v3 compte plusieurs millions de lignes et le travail est
analytique (agrégations, séries temporelles). DuckDB est conçu pour cela, lit directement les CSV,
et s'installe aussi avec `pip`, sans droits administrateur, sur Linux comme sur Windows.

## Utilisation (depuis la racine du dépôt)

```bash
pip install -r module2_stockage/requirements.txt
python module1_creation_donnees/generate.py --sortie data/raw               # si pas encore fait
python module2_stockage/charger.py --donnees data/raw --base data/dynproject3.duckdb
python -m pytest module2_stockage                                           # 30 tests, ~5 s
```

Le chargement des 20 pharmacies prend environ 25 s et produit une base d'environ 430 Mo. Il est suivi de 7 contrôles.
`--force` reconstruit une base existante. `--verifier-seulement` relance les contrôles sans recharger.
Lance les tests de chaque module séparément (`pytest module1_creation_donnees`, puis `pytest module2_stockage`).

Lecture depuis Python :

```python
import duckdb
con = duckdb.connect("data/dynproject3.duckdb", read_only=True)
df = con.sql("SELECT * FROM v_kpi_mensuel_pharmacie ORDER BY mois").df()
```

DBeaver (gratuit) sait aussi ouvrir le fichier `.duckdb` pour explorer la base en SQL.

## Contenu de la base

| Domaine | Tables |
|---|---|
| Référentiels | `fournisseurs`, `pharmacies`, `produits`, `assortiment`, `tarifs_vente`, `emplacements` |
| Achats | `conditions_commerciales`, `ruptures_fournisseurs`, `commandes_entetes/lignes`, `receptions_entetes/lignes` |
| Marketing | `campagnes`, `diffusions` |
| Ventes | `ventes_entetes`, `ventes_lignes` |
| Stock | `inventaires`, `mouvements_stock` |
| Évaluation | schéma `verite` : `uplift_diffusions`, `ventes_perdues_mensuelles` (**à ne pas utiliser pour entraîner les modèles**) |
| Traçabilité | `_chargement` (date, source, lignes par table) |

Vues prêtes pour les modules suivants :

| Vue | Usage |
|---|---|
| `v_lignes_vente` | lignes de ticket enrichies (pharmacie, date, heure, catégorie, marque, montant HT) |
| `v_ventes_jour` | quantités et CA par pharmacie × produit × jour |
| `v_jours_ouverts` | jours d'ouverture observés par pharmacie |
| `v_diffusion_jour` | présence d'une TG / vitrine par pharmacie × produit × jour (base du contrefactuel) |
| `v_kpi_mensuel_pharmacie` | tickets, articles, CA, panier moyen par mois |
| `v_receptions` | réceptions détaillées (fournisseur, type, UG, motif d'écart) |
| `v_taux_service_fournisseur` | livré / commandé, UG, nombre de manquants par fournisseur |
| `v_bilan_stock_mensuel` | stock début + entrées − ventes − démarque = stock fin, par période d'inventaire |

## Contrôles d'intégrité

Au chargement :
- l'en-tête de chaque CSV doit correspondre exactement aux colonnes du schéma ;
- le nombre de lignes chargées doit être égal au nombre de lignes des CSV ;
- toutes les contraintes doivent être respectées.

Une seule erreur suffit : aucune base n'est créée.

Ensuite, `charger.py` lance 7 contrôles SQL :

| Code | Vérification |
|---|---|
| S01 | bilan de stock équilibré |
| S02 | stock jamais négatif, jour par jour |
| S03 | ticket = somme de ses lignes |
| S04 | toute commande livrable a sa réception |
| S05 | aucune vente un dimanche |
| S06 | journal de stock = ventes |
| S07 | aucune vente d'un produit non référencé |

## Sécurité

- **Requêtes SQL** : les chemins de fichiers sont passés à DuckDB en paramètres, jamais concaténés dans le SQL. Un test charge un dossier nommé `l'essai; DROP TABLE produits; --` sans incident.
- **Construction de la base** : elle est d'abord écrite dans un fichier temporaire, puis renommée. Une base existante n'est jamais écrasée sans `--force`, ni laissée à moitié écrite.
- **Emplacement** : la base ne peut pas être écrite dans le dossier des données raw.
- **Contrôles** : ils ouvrent la base en lecture seule.
- **Code** : pas d'accès réseau, pas de commande système, pas de `eval` ni de `pickle`. C'est vérifié par `tests/test_securite_stockage.py`.
