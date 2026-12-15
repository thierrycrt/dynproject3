# Phase 3 — Chargement et affichage

Cette phase charge les tables de la phase 2 dans une **base DuckDB**, puis les affiche dans un **tableau de bord**
(Streamlit) que l'on ouvre dans son navigateur.
Pour comprendre comment ça marche : [FONCTIONNEMENT.md](FONCTIONNEMENT.md).

## Lancer

Depuis la racine du dépôt, après les phases 0, 1 et 2 :

```bash
pip install -r phase3_chargement_affichage/requirements.txt
python -m pytest phase3_chargement_affichage                     # tests (environ 20 s)

# 1. Chargement
python phase3_chargement_affichage/charger.py --entrepot data/entrepot --controle data/controle \
    --base data/dynproject3.duckdb

# 2. Tableau de bord : ouvre http://127.0.0.1:8501
streamlit run phase3_chargement_affichage/tableau_de_bord.py --server.address 127.0.0.1 --client.toolbarMode viewer
```

Sous Windows (PowerShell), écrire la commande de chargement sur une seule ligne, sans `\`.

Pour recharger la base : arrêter le tableau de bord (Ctrl+C), relancer `charger.py` avec `--remplacer`,
puis relancer le tableau de bord. Sous Windows, une base ouverte ne peut pas être remplacée.

Avec Docker :

```bash
docker compose build phase3
docker compose run --rm phase3 python charger.py --entrepot /app/data/entrepot --controle /app/data/controle --base /app/data/dynproject3.duckdb
docker compose up tableau_de_bord           # http://127.0.0.1:8501
```

## Le tableau de bord

| Onglet | Contenu |
|---|---|
| Vue d'ensemble | chiffre d'affaires, marge, tickets, panier moyen ; évolution mensuelle ; par catégorie et par pharmacie |
| Produits | classement ABC d'une pharmacie, 20 meilleurs produits, carte de saisonnalité des catégories |
| Têtes de gondole | effet estimé des têtes de gondole et des vitrines, hausse des ventes par catégorie |
| Achats et stock | unités gratuites par laboratoire, service des fournisseurs, valeur et couverture du stock |
| Qualité des données | résultat de la phase 1 : lignes lues, corrigées, isolées, en quarantaine |

Filtres (barre de gauche) : pharmacies, période, pharmacie test (cachée par défaut).
Chaque graphique a une info-bulle au survol et un bouton « Voir les données ».

## Sécurité

* Le tableau de bord ouvre la base **en lecture seule** : il ne peut rien modifier.
* Les valeurs choisies à l'écran passent en **paramètres** dans les requêtes, jamais collées dans le SQL
  (protection contre l'injection SQL, vérifiée par test).
* Pas de HTML libre dans les pages (`unsafe_allow_html` interdit, vérifié par test).
* Le tableau de bord n'écoute que l'ordinateur local (`--server.address 127.0.0.1` ; en Docker, port ouvert sur 127.0.0.1).
* Le chargement construit la nouvelle base à côté, la vérifie (nombre de lignes de chaque table), puis la met à sa place :
  en cas d'erreur, l'ancienne base reste intacte.
* La base n'est remplacée qu'avec `--remplacer`, et seulement si c'est un fichier `.duckdb`.

## Organisation

| Fichier | Rôle |
|---|---|
| `charger.py` | point d'entrée du chargement, vérification des chemins |
| `chargement/chargement.py` | construction et vérification de la base |
| `tableau_de_bord.py` | pages du tableau de bord |
| `affichage/requetes.py` | toutes les requêtes SQL du tableau de bord |
| `affichage/graphiques.py` | graphiques (couleurs testées pour le daltonisme) |
