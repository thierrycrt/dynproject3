# Étude — API des phases 0 à 3

Statut : **décisions prises le 15/12/2026** (voir section 11). Rien n'est encore codé.

## 1. Objectif

Rendre le projet utilisable par d'autres programmes (front web, Power BI, outil du sponsor), sans passer par la ligne de commande :

1. **lancer** chaque phase (construction, contrôle, transformation, chargement) ;
2. **suivre** une exécution (en cours, terminée, en erreur, journal) ;
3. **lire** les résultats : indicateurs, analyses, qualité des données.

## 2. Ce qu'on garde de l'API v2

L'ancien dépôt `dynproject` a déjà une API FastAPI (`api/`, environ 1 300 lignes). On reprend :

| Élément v2 | Décision v3 |
|---|---|
| FastAPI + Swagger automatique (`/docs`) | **gardé** |
| Routes versionnées `/api/v1/...` | **gardé** |
| Clé API dans l'en-tête `X-API-Key`, comparée en temps constant | **gardé** |
| Erreurs au format standard « problem+json » | **gardé** |
| Calculs longs en tâche de fond, suivis par un identifiant | **gardé** |
| Export du contrat `openapi.json` | **gardé** |
| Lancement des scripts par `subprocess` | **abandonné** : la v3 appelle directement les fonctions des phases |
| Téléchargement d'un fichier par son chemin (`/sorties/{chemin}`) | **abandonné** : risque de lire un fichier hors du projet |

## 3. Choix technique

| Option | Pour | Contre | Choix |
|---|---|---|---|
| **FastAPI** | validation automatique des entrées, Swagger, déjà connu (v2) | — | ✅ |
| Flask | simple | validation et documentation à écrire à la main | |
| Django REST | complet | trop lourd pour ce projet | |

Serveur : `uvicorn`. Base lue : la base DuckDB de la phase 3, en lecture seule.

## 4. Principe de fonctionnement

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant T as Tâche de fond
    C->>A: POST /api/v1/phases/1/executions
    A->>T: lance la phase 1
    A-->>C: 202 Accepted + identifiant
    C->>A: GET /api/v1/executions/{id}
    A-->>C: statut EN_COURS, journal
    T-->>A: terminé
    C->>A: GET /api/v1/executions/{id}
    A-->>C: statut TERMINEE, résumé
```

* Une phase dure de 10 secondes à 1 minute : on ne fait pas attendre le client.
  `POST` lance et répond tout de suite (code 202), `GET` permet de suivre.
* **Une seule exécution à la fois** : deux phases qui écrivent en même temps dans `data/` se gêneraient.
  Une demande pendant une exécution reçoit le code 409 (conflit).
* L'API appelle les fonctions déjà testées (`construire_jeu_de_donnees`, `executer_phase1`…) :
  aucun code de calcul en double.

## 5. Routes proposées

### Santé et suivi (lecture)

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/api/v1/sante` | l'API répond (sans clé) |
| GET | `/api/v1/etat` | quelles phases ont des résultats, et de quand |
| GET | `/api/v1/executions` | les dernières exécutions |
| GET | `/api/v1/executions/{id}` | statut, durée, journal, résumé d'une exécution |

### Lancement des phases (exécution)

| Méthode | Route | Paramètres (JSON) |
|---|---|---|
| POST | `/api/v1/phases/0/executions` | pharmacies, produits, assortiment, début, fin, graine, erreurs |
| POST | `/api/v1/phases/1/executions` | date d'extraction |
| POST | `/api/v1/phases/2/executions` | — |
| POST | `/api/v1/phases/3/executions` | — |
| POST | `/api/v1/chaine/executions` | enchaîne 0 → 3 avec les paramètres de la phase 0 |

**Aucun chemin de fichier n'est accepté.** Les dossiers sont fixes (`data/brut`, `data/controle`, `data/entrepot`,
`data/dynproject3.duckdb`) et réglés côté serveur.

### Données (lecture)

| Route | Contenu | Filtres |
|---|---|---|
| `/api/v1/pharmacies` | liste des pharmacies | — |
| `/api/v1/produits` | catalogue | catégorie, page |
| `/api/v1/ventes/indicateurs` | CA, marge, tickets, panier moyen | pharmacies, mois début, mois fin |
| `/api/v1/ventes/mensuelles` | CA et marge par mois | idem |
| `/api/v1/produits/abc/{pharmacie}` | classement ABC | classe, page |
| `/api/v1/saisonnalite` | indice par catégorie et par mois | catégorie |
| `/api/v1/mises-en-avant/effet` | effet des têtes de gondole et des vitrines | exposition, catégorie |
| `/api/v1/achats/unites-gratuites` | unités gratuites par laboratoire | année |
| `/api/v1/achats/fournisseurs` | service des fournisseurs | — |
| `/api/v1/stock/mensuel` | valeur et couverture du stock | pharmacies, mois |
| `/api/v1/qualite` | résumé de la phase 1 par table et par règle | — |

Ces routes réutilisent les requêtes déjà écrites pour le tableau de bord (`affichage/requetes.py`) :
mêmes chiffres partout, une seule requête à maintenir.

## 6. Sécurité

| Risque | Protection |
|---|---|
| Accès par n'importe qui | clé API (`X-API-Key`) ; **deux clés** : lecture et exécution |
| Clé dans le code | clés lues dans des variables d'environnement, jamais dans le dépôt |
| Exposition sur le réseau | écoute sur `127.0.0.1` par défaut ; en Docker, port ouvert seulement en local |
| Lecture d'un fichier quelconque | aucun chemin accepté en paramètre ; dossiers fixes côté serveur |
| Injection SQL | requêtes paramétrées (`?`), comme dans le tableau de bord |
| Valeurs absurdes (10 000 pharmacies…) | validation automatique avec bornes (mêmes bornes que la phase 0) → code 422 |
| Saturation | une seule exécution à la fois (409) ; pagination et nombre de lignes maximal par réponse |
| Modification des données par la lecture | connexion DuckDB en lecture seule, ouverte à chaque requête |
| Fuite d'informations dans les erreurs | messages d'erreur génériques ; le détail reste dans le journal du serveur |
| Appel depuis un autre site web (CORS) | seul le front Angular est autorisé (`http://localhost:4200` par défaut, réglable) |
| Actions non tracées | journal d'audit : qui a fait quoi, quand, avec quel résultat (section 12) |

## 7. Point technique : Windows et la base ouverte

Sous Windows, un fichier ouvert ne peut pas être remplacé. Si l'API gardait la base ouverte,
la phase 3 ne pourrait pas la recharger. **Solution** : l'API ouvre la base à chaque requête de lecture et la referme aussitôt
(DuckDB l'ouvre en quelques millisecondes), et refuse les lectures pendant un rechargement (code 503, « réessayer »).

## 8. Organisation du code

```
api/
  lancer_api.py        point d'entrée (uvicorn, 127.0.0.1:8000)
  application.py       création de l'application, gestion des erreurs
  reglages.py          dossiers et clés, lus dans les variables d'environnement
  securite.py          vérification des clés (lecture / exécution)
  schemas.py           le contrat : objets d'entrée et de sortie, avec leurs bornes
  executions.py        tâches de fond, verrou « une à la fois », journal
  routes_phases.py     lancement et suivi des phases
  routes_donnees.py    lecture des indicateurs et analyses
  tests/               tests avec le client de test FastAPI
```

## 9. Tests prévus

* chaque route répond avec le bon format (contrat OpenAPI) ;
* sans clé → 401 ; clé de lecture sur une route d'exécution → 403 ;
* paramètre hors bornes → 422 ; deuxième exécution simultanée → 409 ;
* les chiffres de l'API sont égaux à ceux du tableau de bord ;
* aucune route n'accepte de chemin de fichier ; test de sécurité du code comme pour les phases.

## 10. Étapes proposées

| Étape | Contenu | Livrable |
|---|---|---|
| 1 | Routes de **lecture** + sécurité + tests | consulter les résultats depuis un autre programme — **fait** (`api/`) |
| 2 | Routes d'**exécution** des phases + suivi | lancer la chaîne sans ligne de commande — **fait** (`api/`) |
| 3 | Docker, export `openapi.json`, guide développeur | API prête à présenter |

## 11. Décisions

| Question | Décision | Conséquence |
|---|---|---|
| Qui appelle l'API ? | un **front web Angular** | champs JSON en `camelCase` (`chiffreAffairesTtc`) ; CORS ouvert à `http://localhost:4200` ; guide pour l'équipe front |
| Lancer les phases ou seulement lire ? | **les deux** | les étapes 1 et 2 sont nécessaires |
| Accessible hors de l'ordinateur ? | **non, pas pour le moment** | écoute sur `127.0.0.1` seulement ; pas de HTTPS à prévoir maintenant |
| Garder une trace ? | **oui** | journal d'audit (section 12) |

### Mise à jour du 15/12/2026

Le front Angular a été **remplacé par un front HTML simple** (`front_html/`), servi par l'API elle-même sur `/front/` :
rien à installer (Node.js n'est pas disponible sur tous les postes). Le JSON reste en `camelCase`.
L'API a aussi un **mode local sans clé** (`--sans-cle`), à activer explicitement.

### Mise à jour du 17/12/2026

Le front HTML (`front_html/`) a été **supprimé** : les résultats s'affichent dans le tableau de bord Streamlit.
L'API ne sert plus de pages : elle garde ses routes JSON (`/api/v1/...`).

## 12. Journal d'audit

Chaque appel qui **lance** une phase, et chaque refus d'accès, ajoute une ligne au fichier `data/api/journal_audit.jsonl`
(une ligne JSON par événement, on n'efface jamais).

| Champ | Exemple |
|---|---|
| `horodatage` | `2026-12-15T10:05:12+01:00` |
| `utilisateur` | `thierry` : le **nom** associé à la clé, jamais la clé elle-même |
| `action` | `LANCER_PHASE_1`, `ACCES_REFUSE` |
| `parametres` | `{"dateExtraction": "2026-12-15"}` |
| `identifiant_execution` | `EXE-20261215-0007` |
| `resultat` | `ACCEPTEE`, `TERMINEE`, `ERREUR`, `REFUSEE` |
| `adresse` | `127.0.0.1` |

Les clés sont déclarées dans une variable d'environnement, avec un nom et un rôle :
`DYNPROJECT_API_CLES="thierry:execution:<clé>,front:lecture:<clé>"`.
Une route `GET /api/v1/audit` (clé d'exécution) permet de relire le journal.
