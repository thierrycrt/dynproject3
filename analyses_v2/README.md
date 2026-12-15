# Analyses V2 dans la V3

Les scripts d'analyse de la V2 ([dynproject](https://github.com/thierrycrt/dynproject), commit `a7631ca`),
importés dans la V3. Ils lisent les données des phases 1 et 2 de la V3.

## Ce qui a été repris

| Script | Rôle | Sortie (dans `data/analyses_v2/`) |
|---|---|---|
| `moy_ventes_produit.py` | fiche d'un produit : ventes par semaine, diffusions, écart à la référence | `ventes_hebdo_<produit>_<pharmacie>.html` |
| `moy_fiche_emplacement.py` | fiche d'une tête de gondole ou d'une vitrine | `fiche_<emplacement>_<pharmacie>.html` |
| `moy_ventes_tgs.py` | tout le parc de têtes de gondole et vitrines sur une page | `ventes_TGs_<pharmacie>.html` |
| `predic_ventes.py` | prévision de la demande des 4 prochaines semaines (scikit-learn) | `prevision/*.csv` |
| `risque_rupture.py` | risque de rupture à 15, 30 et 60 jours (Monte-Carlo) | `rupture/*.csv`, `*.json` |
| `generer_tuile.py` | tuile d'accueil « produits à risque » | `tuile_couverture_<pharmacie>.html` |
| `backtest_rupture.py` | fiabilité du risque de rupture sur le passé | affichage |
| `tout.py` | lance tout, pour une ou plusieurs pharmacies | tout ce qui précède |

Le code d'analyse (`src/dynproject/`) est celui de la V2. Le premier commit de la branche est la copie exacte ;
le second ne contient que les adaptations, toutes marquées `Adaptation V3` dans le code.

## Ce qui change par rapport à la V2

1. **Lecture** : `adaptation_v3.py` (nouveau) lit l'entrepôt de la phase 2 (`data/entrepot/etoile/*.parquet`)
   et 4 tables propres de la phase 1 (assortiment, tarifs, stock initial, dotations). Il les présente
   avec les tables et colonnes de la V2. Requêtes DuckDB, code pharmacie vérifié et passé en paramètre.
2. **Pas de base SQLite** : `etl.py` et `build_star.py` ne sont pas repris. Les phases 1 et 2 font ce travail.
3. **Stock par semaine** : recalculé (stock initial + réceptions + unités gratuites + dotations − ventes − démarque).
   Un test vérifie qu'il retrouve les inventaires de fin de mois.
4. **Ventes perdues** : lues dans `fait_manquants` (phase 2). Demande = ventes + manquants ;
   une semaine est en rupture si elle a au moins un manquant, comme en V2.
5. **Commandes** : les lignes d'un même produit la même semaine sont regroupées (la V2 n'en avait qu'une).
6. **Emplacements** : têtes de gondole (`TG01`…) et vitrines (`VIT01`…).
7. **Pharmacies** : `PH0001` à `PH0020` lues dans l'entrepôt ; `PH0000` est la pharmacie test.
8. **2 ans de données au lieu de 5** : la prévision garde 26 semaines de test (52 en V2) ;
   le backtest commence un an après le début des données ; la méthode `ml` du risque de rupture
   demande plus d'historique et est ignorée si les données sont trop courtes.
9. **Petits vendeurs** : un produit jamais commandé prend la règle de réappro médiane de la pharmacie ;
   un produit sans vente récente garde une demande plancher de 0,01 par jour.

Pas de reprise de l'API et de l'interface Streamlit de la V2 : la V3 a les siennes.

## Utilisation

Les phases 0, 1 et 2 doivent avoir tourné (dossiers `data/controle` et `data/entrepot`).

```bash
pip install -r analyses_v2/requirements.txt
python -m pytest analyses_v2                                         # ~1 min 30
python analyses_v2/scripts/tout.py --pharmacie PH0001 --rapide       # toutes les analyses d'une pharmacie
python analyses_v2/scripts/moy_ventes_produit.py --pharmacie PH0002 --produit PARA0012 --ouvrir
python analyses_v2/scripts/predic_ventes.py --pharmacie PH0002
python analyses_v2/scripts/risque_rupture.py --pharmacie PH0002
```

Chaque script affiche son aide avec `-h`. Sur Windows, remplacer `/` par `\` dans les chemins.

Autres dossiers : variables `DYNPROJECT_CONTROLE`, `DYNPROJECT_ENTREPOT`, `DYNPROJECT_SORTIE_V2`.

## Durées (une pharmacie, 1 500 produits, 2 ans)

| Script | Durée |
|---|---|
| fiche produit | 2 s |
| fiches emplacements (toutes) | 7 s |
| parc | 19 s |
| prévision (`--rapide`) | 16 s |
| risque de rupture | 46 s |

## Sécurité

* Les dossiers de la V3 sont lus, jamais modifiés (test par empreinte SHA-256).
* Le code pharmacie doit avoir la forme `PH0000` ; il est passé en paramètre SQL, jamais collé dans une requête.
* Les noms de fichiers produits ne gardent que lettres, chiffres, `-` et `_` (pas de `/` ni `..`).
* Les pages HTML échappent les données (Jinja2, test avec une balise `<script>` dans les données).
