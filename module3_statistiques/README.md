# Module 3 — Statistiques descriptives

Calcule les statistiques descriptives du réseau à partir de la base DuckDB du module 2.
Produit un **rapport HTML autonome** (graphiques intégrés, s'ouvre hors ligne) et les **tableaux en CSV**.

## Utilisation (depuis la racine du dépôt)

```bash
pip install -r module3_statistiques/requirements.txt
python module3_statistiques/analyser.py --base data/dynproject3.duckdb --sortie data/statistiques
python -m pytest module3_statistiques          # 30 tests, ~7 s
```

Résultat : `data/statistiques/rapport_statistiques.html` et `data/statistiques/tableaux/*.csv`. Le calcul prend environ 3 s.
Options :
- `--force` remplace un rapport existant ;
- `--inclure-pharmacie-test` compte aussi PH0000, exclue par défaut car ses données sont artificielles.

## Contenu du rapport

| Section | Indicateurs |
|---|---|
| Synthèse | CA TTC, tickets, panier moyen, articles par ticket, couverture de stock |
| 1. Ventes dans le temps | CA mensuel, CA par jour de semaine, passages en caisse par heure |
| 2. Pharmacies | CA annuel par pharmacie, moyennes par taille |
| 3. Produits | CA par catégorie, classes ABC (Pareto), top 15, saisonnalité par catégorie |
| 4. Stocks | stock moyen (unités et valeur), couverture en jours, références à zéro, démarque |
| 5. Achats | taux de service, manquants, unités gratuites, délai réel par fournisseur |
| 6. Têtes de gondole | diffusions, ventes pendant / hors diffusion (comparaison brute) |

La comparaison brute de la section 6 surestime l'effet des têtes de gondole : sur le jeu de 20 pharmacies,
elle donne ×3,6, alors que l'uplift réel est d'environ ×1,75. Les produits mis en avant sont déjà
populaires et de saison. Le module 4 mesurera l'effet causal.

## Organisation du code

- `analyser.py` : ligne de commande.
- `statistiques/indicateurs.py` : une méthode = un indicateur = une requête SQL lisible.
- `statistiques/graphiques.py` : un graphique matplotlib par indicateur, renvoyé en image intégrée.
- `statistiques/rapport.py` : assemble le HTML et écrit les CSV.

## Sécurité et règles de code

- **Base** : ouverte en lecture seule ; un test vérifie qu'elle n'est pas modifiée. Les valeurs sont passées à DuckDB en paramètres.
- **Rapport** : aucun JavaScript, aucune ressource externe. Les textes venant de la base sont échappés ; un test injecte `<script>` dans un libellé.
- **Écrasement** : `--force` ne remplace que le rapport et le dossier `tableaux/`, jamais tes autres fichiers.
- **Code** : pas de réseau, pas de commande système, pas de `eval` ni de `pickle`.
- **Noms** : un test refuse toute variable d'une seule lettre.
