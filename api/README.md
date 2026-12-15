# API — étape 1 : lecture des résultats

API REST (FastAPI) pour le front Angular. Cette étape permet de **lire** les résultats des phases 0 à 3.
Le lancement des phases par l'API viendra à l'étape 2. Conception complète : [docs/ETUDE_API.md](../docs/ETUDE_API.md).

## Lancer

Depuis la racine du dépôt, après la phase 3 (la base `data/dynproject3.duckdb` doit exister) :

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

Filtres des routes de ventes et de stock : `pharmacies` (à répéter : `?pharmacies=PH0001&pharmacies=PH0002`),
`moisDebut`, `moisFin` (`AAAA-MM`). Par défaut : toutes les pharmacies réelles (sans PH0000), toute la période.

Les erreurs suivent le format « problem+json » : `{"type", "title", "status", "detail"}`.

| Code | Sens |
|---|---|
| 401 | clé absente ou inconnue |
| 403 | clé de lecture sur une route réservée à l'exécution |
| 404 | pharmacie inconnue |
| 422 | paramètre invalide (format, bornes) |
| 503 | base absente ou en cours de remplacement : lancer la phase 3, ou réessayer |

## Sécurité

* **Clés** : lues dans `DYNPROJECT_API_CLES`, jamais dans le dépôt. Deux rôles : `lecture` et `execution`.
  Comparaison en temps constant. Clé d'au moins 16 caractères.
* **Journal d'audit** (`data/api/journal_audit.jsonl`) : chaque accès refusé est noté avec le nom, la route et l'adresse.
  La clé n'y est jamais écrite. Les lancements de phase y seront ajoutés à l'étape 2.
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
