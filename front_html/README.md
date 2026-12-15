# Front HTML simple — lecture des résultats

Pages web en **HTML, CSS et JavaScript simples** : rien à installer, pas de Node.js, pas de compilation.
Elles **lisent** les résultats du projet par l'API : indicateurs de ventes, classement ABC, saisonnalité,
effet des têtes de gondole, achats et stock, qualité des données, état des phases.

## Lancer

Le front est servi par l'API elle-même. Depuis la racine du dépôt :

**En local, sans clé (le plus simple) :**

```bash
python -m api.lancer_api --sans-cle
```

Puis ouvrir **http://127.0.0.1:8000/** : les pages s'affichent directement, sans écran de connexion
(le menu indique « Mode local, sans clé »).

**Avec des clés :** déclarer les clés (voir [api/README.md](../api/README.md), « Les clés API, pas à pas »),
lancer `python -m api.lancer_api`, ouvrir http://127.0.0.1:8000/ et coller une clé (une clé de **lecture** suffit).

Dans les deux cas, la même commande sert l'API et les pages.

## Les pages

| Page | Contenu | Routes de l'API utilisées |
|---|---|---|
| Vue d'ensemble | CA, marge, tickets, panier moyen ; courbe mensuelle ; par catégorie et par pharmacie | `/ventes/indicateurs`, `/ventes/mensuelles`, `/ventes/categories`, `/ventes/pharmacies` |
| Produits (ABC) | classement ABC d'une pharmacie, page par page, filtre par classe | `/produits/abc/{codePharmacie}` |
| Saisonnalité | carte de chaleur catégorie × mois (rouge = mois fort, bleu = mois faible) | `/saisonnalite` |
| Têtes de gondole | effet par exposition, hausse des ventes par catégorie | `/mises-en-avant/effet` |
| Achats et stock | unités gratuites par laboratoire, service des fournisseurs, valeur et couverture du stock | `/achats/unites-gratuites`, `/achats/fournisseurs`, `/stock/mensuel` |
| Qualité et phases | état des phases, contrôles de la phase 1, dernières exécutions | `/etat`, `/qualite`, `/executions` |

**Analyses V2** (menu du même nom) : les pages de la V2, refaites dans l'architecture V3 (calculs en phase 2), au design de la V2.

| Page | Contenu | Route de l'API |
|---|---|---|
| Fiche produit | ventes par semaine, bandes de mise en avant, référence sans mise en avant, ventes par mois, diffusions | `/analyses-v2/fiche-produit` |
| Fiche emplacement | ventes par produit vs référence, occupation semaine par semaine, diffusions | `/analyses-v2/fiche-emplacement` |
| Parc de mises en avant | évolution du CA et des volumes, tableau triable par emplacement, CA additionnel par mois | `/analyses-v2/parc` |
| Prévision des ventes | erreur du modèle et des méthodes simples, erreur par catégorie, demande prévue sur 4 semaines | `/analyses-v2/prevision` |
| Risque de rupture | produits les plus à risque à 15, 30 ou 60 jours, compteurs | `/analyses-v2/risques-rupture` |
| Tuile produits à risque | la tuile d'accueil de la V2 | `/analyses-v2/risques-rupture` |

Chaque page a son choix de pharmacie et, pour les fiches et le parc, de période (3, 6, 12 ou 24 mois).

Les filtres (pharmacies, période) sont partagés entre la vue d'ensemble et le stock.
Chaque graphique a une info-bulle au survol ; les courbes ont un bouton « Voir les données ».

## Sécurité

* La clé est gardée dans **sessionStorage** : elle disparaît quand on ferme l'onglet ; jamais dans `localStorage`.
* La clé n'est envoyée **qu'à l'API**. Un seul fichier appelle le réseau : `js/api.js`.
* Si l'API refuse la clé (401), elle est effacée et on revient à l'écran de connexion.
* **Aucun HTML brut** : tout texte est posé avec `textContent`. Une valeur comme `<img onerror=…>` s'affiche telle quelle.
* **Politique de sécurité du contenu** (CSP) : la page ne charge que ses propres fichiers, aucun script écrit dans la page,
  pas d'affichage dans un cadre d'un autre site.
* L'API ne sert que les fichiers du dossier `front_html/` : impossible d'en sortir avec `../`.
* Les données restent protégées par la clé : seules les pages (HTML, CSS, JS) sont lisibles sans clé.

Tout cela est vérifié par `api/tests/test_front_html.py` (`python -m pytest api`).

## Tests du JavaScript (facultatif)

Si Node.js est installé : `node --test front_html/tests/outils.test.js` (mise en forme, graduations, couleurs).

## Organisation

| Fichier | Rôle |
|---|---|
| `index.html` | cadre de la page : menu et zone de contenu |
| `style.css` | couleurs (palette testée pour le daltonisme), mise en page, graphiques |
| `js/application.js` | point d'entrée : connexion, menu, filtres, choix de la page |
| `js/pages.js` | une fonction par page |
| `js/api.js` | appels à l'API avec la clé ; seul fichier qui touche au réseau |
| `js/elements.js` | création des éléments de la page, toujours avec `textContent` |
| `js/graphiques.js` | barres horizontales, courbe mensuelle (SVG), couleurs de la saisonnalité |
| `js/format.js` | nombres, euros, pourcentages, mois à la française |
