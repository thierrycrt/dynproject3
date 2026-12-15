# Phase 2 — Transformation

Cette phase lit les tables propres de la phase 1 et construit :

* un **schéma en étoile** : des dimensions (qui, quoi, où, quand) et des faits (ventes, achats, stock) ;
* des **tables d'analyse** : ventes mensuelles, classement ABC, saisonnalité, effet des têtes de gondole,
  unités gratuites, service des fournisseurs, stock et couverture.

Toutes les transformations sont écrites en **SQL lisible**, dans le dossier `sql/`, et exécutées avec DuckDB.
Pour comprendre la méthode : [FONCTIONNEMENT.md](FONCTIONNEMENT.md).

## Lancer

Depuis la racine du dépôt, après les phases 0 et 1 :

```bash
pip install -r phase2_transformation/requirements.txt
python -m pytest phase2_transformation                          # tests (environ 15 s)

python phase2_transformation/transformer.py --controle data/controle --sortie data/entrepot
python phase2_transformation/evaluer_effet_mises_en_avant.py --source data/brut --entrepot data/entrepot
```

Avec Docker : `docker compose run --rm phase2` (lit `data/controle`, écrit `data/entrepot`).

## Résultats

| Dossier ou fichier | Contenu |
|---|---|
| `etoile/` | `dim_*` et `fait_*` en Parquet (lisible par DuckDB, pandas, Power BI) |
| `analyses/` | `analyse_*` en Parquet et en CSV (`;`, décimale `,`, lisible dans Excel) |
| `dictionnaire_des_donnees.csv` | chaque table, chaque colonne, son type, le nombre de lignes |
| `manifeste.json` | tables produites et durée |
| `evaluation_effet_mises_en_avant.csv` | écrit par le script d'évaluation |

## Les tables

| Table | Une ligne par… |
|---|---|
| `dim_date` | jour (mois, semaine, saison, jour ouvert) |
| `dim_produit`, `dim_pharmacie`, `dim_fournisseur`, `dim_emplacement` | produit, pharmacie, fournisseur, emplacement |
| `fait_lignes_ventes` | ligne de ticket, avec montant HT et marge estimée |
| `fait_tickets` | ticket de caisse |
| `fait_ventes_jour` | pharmacie × produit × jour, avec la mise en avant du jour |
| `fait_achats` | ligne de commande, avec la réception et les unités gratuites |
| `fait_stock_fin_de_mois`, `fait_demarque`, `fait_diffusions` | inventaire, perte, mise en avant |
| `fait_manquants` | unités demandées mais pas servies (stock vide), chiffre d'affaires perdu estimé |
| `analyse_ventes_mensuelles` | pharmacie × mois × catégorie : quantités, CA, marge |
| `analyse_tickets_mensuels` | pharmacie × mois : tickets par jour, panier moyen |
| `analyse_abc_produits` | pharmacie × produit : classe A, B ou C sur 12 mois |
| `analyse_saisonnalite_categories` | catégorie × mois de l'année : indice saisonnier |
| `analyse_effet_mises_en_avant` | diffusion : ventes réelles, ventes attendues sans elle, effet estimé |
| `analyse_effet_mises_en_avant_synthese` | exposition × catégorie : effet moyen et ventes supplémentaires |
| `analyse_unites_gratuites` | fournisseur × année : unités gratuites et leur valeur |
| `analyse_service_fournisseurs` | fournisseur : taux de service, ruptures, délai |
| `analyse_stock_mensuel` | pharmacie × mois : valeur du stock, couverture en jours, démarque |

Tables des analyses reprises de la V2 (fichier `07_semaines.sql`, puis Python) :

| Table | Une ligne par… |
|---|---|
| `dim_assortiment`, `dim_tarif_vente` | produit d'une pharmacie (fournisseur habituel) ; prix de vente par année |
| `fait_ventes_stock_semaine` | pharmacie × produit × semaine : ventes, manquants, demande, stock recalculé, en-cours, rupture |
| `fait_diffusions_semaine` | diffusion × semaine diffusée |
| `analyse_semaines_mises_en_avant` | semaine mise en avant (avec sa référence sans mise en avant) ou semaine qui suit |
| `analyse_prevision_ventes` | pharmacie × produit × semaine à venir (4 semaines) : demande prévue |
| `analyse_prevision_evaluation` | pharmacie × méthode × horizon : erreur sur les 26 semaines de test |
| `analyse_prevision_categories` | pharmacie × catégorie : erreur du modèle |
| `analyse_risque_rupture` | pharmacie × produit en stock : probabilité de rupture à 15, 30, 60 jours |
| `analyse_risque_rupture_synthese` | pharmacie : compteurs de la tuile d'accueil |

## Résultat sur le jeu complet

32 tables en environ 10 minutes sur 2 cœurs : 10 secondes pour le SQL, 4 min 30 pour la prévision, 5 min pour le risque de rupture.
Effet estimé des têtes de gondole : ×1,80.
L'effet réellement apporté (vérité terrain) est de ×1,81 : écart de 0,5 %.

Prévision (moyenne des 20 pharmacies, 26 semaines de test) : erreur (WAPE) du modèle 57 %, contre 62 % pour la moyenne des 4 dernières semaines, la meilleure méthode simple. Le modèle sous-estime de 11 %.

## Sécurité

* Les fichiers de la phase 1 sont lus, jamais modifiés.
* Pendant les requêtes SQL, DuckDB **ne peut ni lire ni écrire de fichier** (réglage verrouillé) :
  un test vérifie qu'une requête piégée est bloquée.
* Les fichiers SQL ne contiennent aucune instruction d'accès aux fichiers (`COPY`, `ATTACH`, `read_csv`…) : vérifié par test.
* La phase 2 ne lit jamais `_verite_terrain/` : seul le script d'évaluation l'utilise.
* Écriture uniquement dans `--sortie` ; un dossier rempli n'est vidé qu'avec `--remplacer` et s'il contient `RESULTAT_PHASE2.txt`.

## Organisation

| Fichier | Rôle |
|---|---|
| `transformer.py` | point d'entrée, vérification des dossiers |
| `evaluer_effet_mises_en_avant.py` | comparaison avec la vérité terrain |
| `transformation/execution.py` | chargement, exécution des SQL, export |
| `sql/01_preparation.sql` | typage des colonnes |
| `sql/02_dimensions.sql` | dimensions |
| `sql/03_faits.sql` | faits |
| `sql/04_analyses_ventes.sql` | ventes mensuelles, tickets, ABC, saisonnalité |
| `sql/05_analyse_mises_en_avant.sql` | effet des têtes de gondole et des vitrines |
| `sql/06_analyses_achats_stock.sql` | unités gratuites, fournisseurs, stock |
