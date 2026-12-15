# dynproject3 — Outil statistique et prévisionnel pour la parapharmacie

Projet d'étude en data analyse et IA : ventes de parapharmacie, stocks, commandes,
unités gratuites, têtes de gondole et prévision.

## Architecture en 4 phases

Chaque phase ne lit que les sorties de la phase précédente. Chacune a son dossier, son README et ses tests.

| Phase | Dossier | Rôle | État |
|---|---|---|---|
| 0 | `phase0_construction_donnees/` | Construit des données réalistes (ventes, stock, commandes, unités gratuites, têtes de gondole), avec ou sans erreurs injectées | ✅ |
| 1 | `phase1_extraction_controle/` | Extraction et contrôle : corrections, valeurs manquantes, doublons, règles métier, quarantaine, rapport qualité | ✅ |
| 2 | — | Transformation : schéma en étoile, puis modèles d'analyse | à faire |
| 3 | — | Chargement en base et affichage | à faire |

Les phases seront ensuite disponibles par API.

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

Les tests se lancent phase par phase : chaque phase a son propre `conftest.py`.

Ou avec Docker : `mkdir data`, puis `docker compose run --rm phase0` et `docker compose run --rm phase1`.

Les données générées vont dans `data/`, ignoré par git : elles se reconstruisent à l'identique avec la même `--graine`.
