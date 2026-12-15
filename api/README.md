# API — lecture des résultats et lancement des phases

API REST (FastAPI) pour le front Angular. Elle permet de **lire** les résultats des phases 0 à 3 (étape 1)
et de **lancer** ces phases puis de suivre leur exécution (étape 2). Conception : [docs/ETUDE_API.md](../docs/ETUDE_API.md).

## Lancer

Depuis la racine du dépôt. La base `data/dynproject3.duckdb` peut être construite par l'API elle-même (route `/chaine/executions`).

```bash
pip install -r api/requirements.txt
python -m pytest api                                   # tests (environ 10 s)

# 1. Créer les clés (une fois) : nom:role:cle, séparés par des virgules
export DYNPROJECT_API_CLES="thierry:execution:$(python -c 'import secrets; print(secrets.token_urlsafe(32))'),front:lecture:$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
echo $DYNPROJECT_API_CLES                              # noter les clés

# 2. Lancer : http://127.0.0.1:8000/docs
python -m api.lancer_api
```

Sous Windows (PowerShell) : `$env:DYNPROJECT_API_CLES = "thierry:execution:<clé>,front:lecture:<clé>"`.

Dans Swagger (`/docs`), bouton **Authorize** : coller la clé. Depuis Angular, envoyer l'en-tête `X-API-Key`.

## Routes

Toutes les routes commencent par `/api/v1`. Les champs JSON sont en `camelCase`.

| Route | Clé | Contenu |
|---|---|---|
| `GET /sante` | aucune | l'API répond |
| `GET /etat` | lecture | résultats disponibles pour chaque phase, et leur date |
| `GET /pharmacies` | lecture | liste des pharmacies |
| `GET /produits?categorie=&page=&taillePage=` | lecture | catalogue, page par page |
| `GET /ventes/indicateurs` | lecture | CA, marge, tickets, panier moyen |
| `GET /ventes/mensuelles` | lecture | CA et marge par mois |
| `GET /ventes/categories` | lecture | CA et marge par catégorie |
| `GET /ventes/pharmacies` | lecture | CA, tickets, panier moyen par pharmacie |
| `GET /produits/abc/{codePharmacie}?classe=&page=` | lecture | classement ABC |
| `GET /saisonnalite?categorie=` | lecture | indice saisonnier par catégorie et par mois |
| `GET /mises-en-avant/effet` | lecture | effet des têtes de gondole et des vitrines |
| `GET /achats/unites-gratuites?annee=` | lecture | unités gratuites par laboratoire |
| `GET /achats/fournisseurs` | lecture | service des fournisseurs |
| `GET /stock/mensuel` | lecture | valeur et couverture du stock |
| `GET /qualite` | lecture | résumé de la phase 1 |
| `GET /audit?nombre=` | exécution | derniers événements du journal d'audit |

### Lancement et suivi des phases (étape 2)

| Route | Clé | Rôle |
|---|---|---|
| `POST /phases/0/executions` | exécution | construction des données (remplace `data/brut`) ; corps JSON facultatif ci-dessous |
| `POST /phases/1/executions` | exécution | extraction et contrôle ; corps facultatif `{"dateExtraction": "AAAA-MM-JJ"}` |
| `POST /phases/2/executions` | exécution | transformation |
| `POST /phases/3/executions` | exécution | chargement de la base (lectures en 503 pendant quelques secondes) |
| `POST /chaine/executions` | exécution | phases 0 à 3 à la suite ; mêmes champs que la phase 0, plus `dateExtraction` |
| `GET /executions?nombre=` | lecture | dernières exécutions |
| `GET /executions/{identifiant}` | lecture | statut, phase en cours, journal, résumé de chaque phase, message d'erreur |

Corps de la phase 0 (tous les champs sont facultatifs) :

```json
{"nombrePharmacies": 20, "nombreProduits": 2000, "nombreProduitsParPharmacie": 1500,
 "dateDebut": "2024-12-01", "dateFin": "2026-11-30", "graine": 42, "avecPharmacieTest": true,
 "multiplicateurErreurs": 1}
```

Un lancement répond tout de suite **202** avec l'identifiant (`EXE-AAAAMMJJ-HHMMSS-xxxx`) et l'en-tête `Location`.
Le front interroge ensuite `GET /executions/{identifiant}` jusqu'à ce que `statut` vaille `TERMINEE` ou `ERREUR`.
Statuts : `EN_COURS`, `TERMINEE`, `ERREUR`, `INTERROMPUE` (serveur arrêté pendant l'exécution).

Filtres des routes de ventes et de stock : `pharmacies` (à répéter : `?pharmacies=PH0001&pharmacies=PH0002`),
`moisDebut`, `moisFin` (`AAAA-MM`). Par défaut : toutes les pharmacies réelles (sans PH0000), toute la période.

Les erreurs suivent le format « problem+json » : `{"type", "title", "status", "detail"}`.

| Code | Sens |
|---|---|
| 401 | clé absente ou inconnue |
| 403 | clé de lecture sur une route réservée à l'exécution |
| 404 | pharmacie ou exécution inconnue |
| 409 | une exécution est déjà en cours |
| 422 | paramètre invalide (format, bornes) |
| 503 | base absente ou en cours de remplacement : lancer la phase 3, ou réessayer |

## Sécurité

* **Clés** : lues dans `DYNPROJECT_API_CLES`, jamais dans le dépôt. Deux rôles : `lecture` et `execution`.
  Comparaison en temps constant. Clé d'au moins 16 caractères.
* **Journal d'audit** (`data/api/journal_audit.jsonl`) : chaque lancement (accepté, refusé, terminé, en erreur)
  et chaque accès refusé est noté avec le nom, l'action, les paramètres et l'adresse. La clé n'y est jamais écrite.
* **Une seule exécution à la fois** (409 sinon) : deux phases n'écrivent jamais en même temps dans `data/`.
* **Pas de commande système** : l'API appelle directement les fonctions des phases, dans les dossiers fixes du projet.
* **Bornes plus serrées** qu'en ligne de commande pour la phase 0 (50 pharmacies, 3 000 produits, 3 ans au plus).
* **Historique** : chaque exécution est enregistrée dans `data/api/executions/` et relue au redémarrage.
* **Accès local seulement** : l'API écoute sur `127.0.0.1`.
* **CORS** : seul `http://localhost:4200` (front Angular) est autorisé ; réglable avec `DYNPROJECT_API_ORIGINES`.
* **Entrées vérifiées** avant toute requête : format des codes et des mois, bornes des pages (422 sinon).
* **Requêtes paramétrées** (`?`) : aucune valeur reçue n'est collée dans le SQL.
* **Aucun chemin de fichier** n'est accepté : les dossiers sont fixes côté serveur.
* **Base en lecture seule**, ouverte et refermée à chaque requête (la phase 3 peut la remplacer, même sous Windows).
* **Erreurs** : aucun détail interne n'est renvoyé au client ; il reste dans le journal du serveur.

## Organisation

| Fichier | Rôle |
|---|---|
| `lancer_api.py` | point d'entrée (127.0.0.1:8000) |
| `application.py` | création de l'application, erreurs, CORS, en-têtes de sécurité |
| `reglages.py` | dossiers, clés et origines, lus dans l'environnement |
| `securite.py` | vérification de la clé et du rôle |
| `audit.py` | journal d'audit |
| `base.py` | connexion en lecture seule à chaque requête |
| `schemas.py` | le contrat JSON (camelCase) |
| `requetes_api.py` | requêtes propres à l'API (les autres viennent du tableau de bord) |
| `routes_donnees.py` | routes de lecture des résultats |
| `routes_systeme.py` | santé, état des phases, audit |
| `routes_phases.py` | lancement et suivi des phases |
| `executions.py` | tâches de fond, une à la fois, historique, journal d'audit |
| `phases.py` | appel des fonctions des phases 0 à 3 dans les dossiers fixes |
