# dynproject3 — Outil statistique et prévisionnel pour la parapharmacie

Projet d'étude (data analyse & IA) : ventes de parapharmacie, stocks, commandes, unités gratuites,
têtes de gondole et prévision. Le projet est découpé en modules qui s'enchaînent ; chaque module a
son README, ses tests et ne lit que les sorties du module précédent.

| Module | Dossier | Rôle | État |
|---|---|---|---|
| 1 | `module1_creation_donnees/` | Génère les données raw réalistes (20 pharmacies + pharmacie test, 2 ans) et contrôle leur cohérence | ✅ |
| 2 | `module2_stockage/` | Charge les données dans une base DuckDB contrainte + vues analytiques + contrôles SQL | ✅ |
| 3 | — | Analyse statistique descriptive | à faire |
| 4 | — | Analyse contrefactuelle des têtes de gondole | à faire |
| 5 | — | Prévision des ventes et du réapprovisionnement | à faire |

## Démarrage rapide (Linux / Windows)

```bash
python -m venv .venv
source .venv/bin/activate                    # Windows : .venv\Scripts\activate
pip install -r module2_stockage/requirements.txt       # inclut les dépendances du module 1
python -m pytest module1_creation_donnees
python -m pytest module2_stockage
python module1_creation_donnees/generate.py --sortie data/raw
python module1_creation_donnees/controle_coherence.py --donnees data/raw
python module2_stockage/charger.py --donnees data/raw --base data/dynproject3.duckdb
```

Lance les tests module par module : chaque module a son propre `conftest.py`.

Les données générées et la base DuckDB vont dans `data/` (ignoré par git : elles se régénèrent à l'identique avec la même `--seed`).
