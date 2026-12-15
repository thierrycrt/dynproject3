# dynproject3 — Outil statistique et prévisionnel pour la parapharmacie

Projet d'étude en data analyse et IA : ventes de parapharmacie, stocks, commandes,
unités gratuites, têtes de gondole et prévision.

## Architecture en 4 phases

Chaque phase ne lit que les sorties de la phase précédente. Chacune a son dossier, son README et ses tests.

| Phase | Dossier | Rôle | État |
|---|---|---|---|
| 0 | `phase0_construction_donnees/` | Construit des données réalistes (ventes, stock, commandes, unités gratuites, têtes de gondole), avec ou sans erreurs injectées | ✅ |
| 1 | `phase1_extraction_controle/` | Extraction et contrôle : corrections, valeurs manquantes, doublons, règles métier, quarantaine, rapport qualité | ✅ |
| 2 | `phase2_transformation/` | Transformation en SQL : schéma en étoile, analyses (ABC, saisonnalité, effet des têtes de gondole, unités gratuites, stock) | ✅ |
| 3 | `phase3_chargement_affichage/` | Chargement dans une base DuckDB et tableau de bord Streamlit (5 onglets) | ✅ |

Les **analyses de la V2** (fiche produit, fiche emplacement, parc, prévision, risque de rupture, tuile)
sont refaites dans l'architecture V3 : calculs en phase 2, chargement en phase 3, routes `/analyses-v2/...` de l'API,
et 6 pages du front HTML au design de la V2 (menu « Analyses V2 »).

Une **API** (FastAPI) donne accès aux résultats et lance les phases : voir [api/README.md](api/README.md)
et l'étude [docs/ETUDE_API.md](docs/ETUDE_API.md). Étape 1 (lecture) ✅ ; étape 2 (lancement et suivi des phases) ✅.

Un **front HTML simple** (rien à installer) lit ces résultats dans le navigateur :
`python -m api.lancer_api --sans-cle`, puis ouvrir http://127.0.0.1:8000/ — voir [front_html/README.md](front_html/README.md).

## Démarrage rapide

```bash
python -m venv .venv
source .venv/bin/activate                 # Windows : .venv\Scripts\activate
pip install -r phase0_construction_donnees/requirements.txt
python -m pytest phase0_construction_donnees
python phase0_construction_donnees/construire_donnees.py --sortie data/brut            # jeu propre
python phase0_construction_donnees/construire_donnees.py --sortie data/brut_erreurs --erreurs   # avec erreurs pour la phase 1
```

Puis la phase 1 :

```bash
pip install -r phase1_extraction_controle/requirements.txt
python -m pytest phase1_extraction_controle
python phase1_extraction_controle/extraire_et_controler.py --source data/brut --sortie data/controle
```

Puis la phase 2 :

```bash
pip install -r phase2_transformation/requirements.txt
python -m pytest phase2_transformation
python phase2_transformation/transformer.py --controle data/controle --sortie data/entrepot
```

Puis la phase 3 (tableau de bord sur http://127.0.0.1:8501) :

```bash
pip install -r phase3_chargement_affichage/requirements.txt
python -m pytest phase3_chargement_affichage
python phase3_chargement_affichage/charger.py --entrepot data/entrepot --controle data/controle --base data/dynproject3.duckdb
streamlit run phase3_chargement_affichage/tableau_de_bord.py --server.address 127.0.0.1 --client.toolbarMode viewer
```

Les tests se lancent phase par phase : chaque phase a son propre `conftest.py`.

Ou avec Docker : `mkdir data`, puis `docker compose run --rm phase0`, `phase1` et `phase2` ; pour la phase 3, voir son README.

Les données générées vont dans `data/`, ignoré par git : elles se reconstruisent à l'identique avec la même `--graine`.
