# dynproject3 — Outil statistique et prévisionnel pour la parapharmacie

Projet d'étude (data analyse & IA) : ventes de parapharmacie, stocks, commandes, unités gratuites,
têtes de gondole et prévision. Le projet est découpé en modules qui s'enchaînent ; chaque module a
son README, ses tests et ne lit que les sorties du module précédent.

| Module | Dossier | Rôle | État |
|---|---|---|---|
| 1 | `module1_creation_donnees/` | Génère les données raw réalistes (20 pharmacies + pharmacie test, 2 ans) et contrôle leur cohérence | ✅ |
| 2 | `module2_stockage/` | Extraction et contrôle : copie brute intacte, contrôles, quarantaine, rapport qualité, base DuckDB | ✅ |
| 3 | `module3_statistiques/` | Rapport HTML de statistiques descriptives (ventes, produits, stocks, achats, TG) + CSV | ✅ |
| 4 | — | Analyse contrefactuelle des têtes de gondole | à faire |
| 5 | — | Prévision des ventes et du réapprovisionnement | à faire |

## Démarrage rapide (Linux / Windows)

```bash
python -m venv .venv
source .venv/bin/activate                    # Windows : .venv\Scripts\activate
pip install -r module3_statistiques/requirements.txt   # inclut les dépendances des modules 1 et 2
python -m pytest module1_creation_donnees
python -m pytest module2_stockage
python -m pytest module3_statistiques
python module1_creation_donnees/generate.py --sortie data/raw --anomalies
python module2_stockage/charger.py --donnees data/raw --base data/dynproject3.duckdb
python module3_statistiques/analyser.py --base data/dynproject3.duckdb --sortie data/statistiques
```

Lance les tests module par module : chaque module a son propre `conftest.py`.

`--anomalies` ajoute des erreurs réalistes (doublons, accents, dates futures…) que le module 2 met en quarantaine ;
le rapport qualité est écrit dans `data/rapport_qualite.html`. Sans cette option, les données sont parfaites
et `module1_creation_donnees/controle_coherence.py` permet de le vérifier.

Les données générées et la base DuckDB vont dans `data/` (ignoré par git : elles se régénèrent à l'identique avec la même `--seed`).
