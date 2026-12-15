# Front Angular — lecture des résultats

Application web locale qui **lit** les résultats du projet par l'API (`api/`) : indicateurs de ventes,
classement ABC, saisonnalité, effet des têtes de gondole, achats et stock, qualité des données, état des phases.
Elle ne lance aucune phase : une clé API de **lecture** suffit.

## Prérequis

* **Node.js 22** ou plus récent (https://nodejs.org), sur Linux comme sur Windows.
* L'**API lancée** sur http://127.0.0.1:8000 (voir [api/README.md](../api/README.md)), avec une base chargée.
* Une **clé API** (voir `api/README.md`, section « Les clés API, pas à pas »).

## Lancer

Depuis le dossier `front_angular/` :

```bash
npm install          # une seule fois : installe Angular dans node_modules/
npm start            # lance le front sur http://localhost:4200
```

Ouvrir **http://localhost:4200** (et non 127.0.0.1:4200 : l'API n'accepte que l'adresse `localhost:4200`).
Coller la clé API, puis « Se connecter ».

Tests : `npm test -- --watch=false` (12 tests, environ 2 s). Version optimisée : `npm run build` (dossier `dist/`).

## Les pages

| Page | Contenu | Routes de l'API utilisées |
|---|---|---|
| Vue d'ensemble | CA, marge, tickets, panier moyen ; courbe mensuelle ; par catégorie et par pharmacie | `/ventes/indicateurs`, `/ventes/mensuelles`, `/ventes/categories`, `/ventes/pharmacies` |
| Produits (ABC) | classement ABC d'une pharmacie, page par page, filtre par classe | `/produits/abc/{codePharmacie}` |
| Saisonnalité | carte de chaleur catégorie × mois (rouge = mois fort, bleu = mois faible) | `/saisonnalite` |
| Têtes de gondole | effet par exposition, hausse des ventes par catégorie | `/mises-en-avant/effet` |
| Achats et stock | unités gratuites par laboratoire, service des fournisseurs, valeur et couverture du stock | `/achats/unites-gratuites`, `/achats/fournisseurs`, `/stock/mensuel` |
| Qualité et phases | état des phases, contrôles de la phase 1, dernières exécutions | `/etat`, `/qualite`, `/executions` |

Les filtres (pharmacies, période) sont partagés entre les pages. Chaque graphique a une info-bulle au survol.

## Sécurité

* La clé est gardée dans **sessionStorage** : elle disparaît quand on ferme l'onglet. Jamais dans le code, jamais dans `localStorage`.
* La clé n'est envoyée **qu'à l'API** (`http://127.0.0.1:8000`), jamais à un autre site (vérifié par test).
* Si l'API refuse la clé (401), elle est effacée et on revient à l'écran de connexion.
* Aucun HTML brut n'est inséré dans les pages : Angular affiche tout texte venant des données comme du texte
  (vérifié par test ; `innerHTML` et `bypassSecurityTrust` sont interdits, vérifié par `api/tests/test_securite.py`).
* Une **politique de sécurité du contenu** (CSP, dans `src/index.html`) n'autorise que les fichiers du front et l'appel à l'API locale.

## Organisation

| Dossier ou fichier | Rôle |
|---|---|
| `src/app/configuration.ts` | adresse de l'API |
| `src/app/modeles.ts` | forme des réponses de l'API (suit `api/schemas.py`) |
| `src/app/services/` | clé API, intercepteur qui l'ajoute aux appels, filtres partagés, messages d'erreur |
| `src/app/composants/` | carte indicateur, barres horizontales, courbe mensuelle (SVG), filtres, chargement |
| `src/app/pages/` | une page par sujet, plus la connexion |
| `src/app/outils/format.ts` | nombres, euros, pourcentages, mois à la française |
| `src/app/tests/` | tests (Vitest) |
