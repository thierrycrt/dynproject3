# API — lecture des résultats et lancement des phases

API REST (FastAPI). Elle permet de **lire** les résultats des phases 0 à 3 (étape 1)
et de **lancer** ces phases puis de suivre leur exécution (étape 2). Conception : [docs/ETUDE_API.md](../docs/ETUDE_API.md).

## Lancer

Depuis la racine du dépôt :

```bash
pip install -r api/requirements.txt
python -m pytest api                 # tests (environ 10 s)
```

Deux façons de lancer :

```bash
# Seul sur ton ordinateur, sans clé (le plus simple pour travailler en local) :
python -m api.lancer_api --sans-cle  # puis ouvrir http://127.0.0.1:8000/docs

# Avec des clés (pour une démo, ou si quelqu'un d'autre utilise l'API) :
python -m api.lancer_api             # créer d'abord les clés : section « Les clés API, pas à pas »
```

**Mode `--sans-cle`** : aucune clé n'est demandée et toutes les routes sont ouvertes (lecture et lancement des phases).
L'API n'écoute que ton ordinateur (`127.0.0.1`) ; chaque action est notée au nom de `local` dans le journal d'audit.
Ce mode ne s'active qu'avec l'option : sans elle, et dans Docker, les clés restent obligatoires.
`GET /api/v1/sante` indique `"cleObligatoire": false` dans ce mode.

L'API sert aussi le **front HTML simple** sur http://127.0.0.1:8000/ (voir [front_html/README.md](../front_html/README.md)).

La base `data/dynproject3.duckdb` peut être construite par l'API elle-même (route `/chaine/executions`).

## Les clés API, pas à pas

### À quoi servent-elles ?

Chaque appel à l'API (sauf `/sante`) doit présenter une **clé** : un long mot de passe aléatoire.
Sans clé valable, l'API répond `401`. Chaque clé a :

* un **nom** : il apparaît dans le journal d'audit (qui a fait quoi) ;
* un **rôle** : `lecture` (lire les résultats) ou `execution` (lire **et** lancer les phases).

Exemple : une clé `thierry` en `execution` pour toi, une clé `front` en `lecture` pour le front HTML.

### Étape 1 — Générer une clé

Cette commande fonctionne sous Linux et sous Windows. Elle affiche une clé aléatoire de 43 caractères :

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Lance-la **une fois par clé** (deux fois pour deux clés) et garde les résultats de côté.
Exemple de résultat : `q3Zr8VtLm0Xk2yP9wA7sD4fG1hJ6kL5zX8cV3bN0mQe`.

### Étape 2 — Déclarer les clés

L'API lit les clés dans la variable d'environnement `DYNPROJECT_API_CLES`, au format :

```
nom:role:cle,nom:role:cle
```

Deux-points entre le nom, le rôle et la clé ; une virgule entre deux clés ; aucun espace.

**Linux (pour la session en cours) :**

```bash
export DYNPROJECT_API_CLES="thierry:execution:<clé n°1>,front:lecture:<clé n°2>"
```

Pour ne pas la retaper à chaque fois : ajouter cette ligne à la fin du fichier `~/.bashrc`, puis ouvrir un nouveau terminal.

**Windows, PowerShell (pour la session en cours) :**

```powershell
$env:DYNPROJECT_API_CLES = "thierry:execution:<clé n°1>,front:lecture:<clé n°2>"
```

Pour la garder de façon permanente (pour ton compte Windows), puis fermer et rouvrir PowerShell :

```powershell
[Environment]::SetEnvironmentVariable("DYNPROJECT_API_CLES", "thierry:execution:<clé n°1>,front:lecture:<clé n°2>", "User")
```

Au lancement, l'API vérifie les clés et s'arrête avec un message clair si une clé est mal écrite :
nom avec des espaces, rôle inconnu, clé de moins de 16 caractères, même clé pour deux noms, ou variable absente.

### Étape 3 — Utiliser une clé

La clé s'envoie dans l'en-tête HTTP **`X-API-Key`**.

**Dans Swagger** (http://127.0.0.1:8000/docs) : bouton **Authorize** en haut à droite, coller la clé, **Authorize**.
Toutes les routes essayées ensuite l'utilisent.

**En ligne de commande** (Linux, ou Windows avec `curl.exe`) :

```bash
curl -H "X-API-Key: <clé n°2>" http://127.0.0.1:8000/api/v1/ventes/indicateurs
curl -X POST -H "X-API-Key: <clé n°1>" http://127.0.0.1:8000/api/v1/phases/2/executions
```

**Dans le front HTML** (http://127.0.0.1:8000/) : coller la clé dans l'écran de connexion.
Elle reste dans l'onglet et disparaît à sa fermeture.

**Depuis un programme JavaScript** : ajouter l'en-tête à chaque appel :

```javascript
const reponse = await fetch('http://127.0.0.1:8000/api/v1/ventes/indicateurs', { headers: { 'X-API-Key': cle } });
```

**Avec Docker** : `docker compose up api` reprend la variable `DYNPROJECT_API_CLES` du terminal où on lance la commande.
On peut aussi l'écrire dans un fichier `.env` à la racine du dépôt (`DYNPROJECT_API_CLES=...`) :
ce fichier est ignoré par git.

### Ce qu'il ne faut jamais faire

* Écrire une clé dans le code, dans un fichier suivi par git, ou dans un message.
* Donner la clé `execution` au front si celui-ci n'a besoin que de lire.
* Réutiliser la même clé pour deux personnes : le journal d'audit ne saurait plus qui a fait quoi.

### Changer ou retirer une clé

Générer une nouvelle clé (étape 1), remplacer l'ancienne dans `DYNPROJECT_API_CLES` (étape 2), puis **relancer l'API**.
L'ancienne clé ne marche plus aussitôt. Pour retirer l'accès de quelqu'un, enlever simplement sa partie `nom:role:cle`.

### Que répond l'API ?

| Situation | Réponse |
|---|---|
| pas de clé, ou clé inconnue | `401 Non authentifié` |
| clé `lecture` sur une route de lancement ou sur `/audit` | `403 Accès refusé` |
| clé valable | la réponse normale |

Chaque refus est noté dans `data/api/journal_audit.jsonl`, avec le nom (si la clé est connue), la route et l'heure.
La clé elle-même n'y est jamais écrite.

## Routes

Toutes les routes commencent par `/api/v1`. Les champs JSON sont en `camelCase` (`chiffreAffairesTtc`).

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
| `GET /analyses-v2/produits?pharmacie=&texte=&nombre=` | lecture | produits d'une pharmacie, les plus mis en avant d'abord |
| `GET /analyses-v2/emplacements?pharmacie=` | lecture | têtes de gondole et vitrines d'une pharmacie |
| `GET /analyses-v2/fiche-produit?pharmacie=&produit=&semaines=` | lecture | fiche produit de la V2 (13 à 104 semaines, défaut 52) |
| `GET /analyses-v2/fiche-emplacement?pharmacie=&emplacement=&semaines=` | lecture | fiche d'une tête de gondole ou d'une vitrine |
| `GET /analyses-v2/parc?pharmacie=&semaines=` | lecture | parc : CA additionnel, gain, rentabilité par emplacement et par mois |
| `GET /analyses-v2/prevision?pharmacie=&texte=&nombre=` | lecture | qualité des méthodes de prévision et demande prévue sur 4 semaines |
| `GET /analyses-v2/risques-rupture?pharmacie=&horizon=&niveau=&nombre=` | lecture | risque de rupture à 15, 30 ou 60 jours |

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
* **CORS** : le front HTML est servi par l'API (même adresse). Un autre front web doit être déclaré dans `DYNPROJECT_API_ORIGINES`
  (par défaut `http://localhost:4200`).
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
| `routes_analyses_v2.py`, `analyses_v2.py` | routes et calculs des pages reprises de la V2 |
| `routes_systeme.py` | santé, état des phases, audit |
| `routes_phases.py` | lancement et suivi des phases |
| `executions.py` | tâches de fond, une à la fois, historique, journal d'audit |
| `phases.py` | appel des fonctions des phases 0 à 3 dans les dossiers fixes |
