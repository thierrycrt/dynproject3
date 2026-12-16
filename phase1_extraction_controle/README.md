# Phase 1 — Extraction et contrôle

Cette phase lit les fichiers bruts de la phase 0 **sans jamais les modifier**.
Elle corrige ce qui peut l'être, isole les retours clients et met en quarantaine les lignes fausses.
Chaque décision est expliquée : rien n'est jeté en silence.

Pour comprendre comment les contrôles fonctionnent : [FONCTIONNEMENT.md](FONCTIONNEMENT.md).

## Lancer

Depuis la racine du dépôt, après la phase 0 :

```bash
pip install -r phase1_extraction_controle/requirements.txt
python -m pytest phase1_extraction_controle                       # tests (moins de 10 s)

python phase1_extraction_controle/extraire_et_controler.py --source data/brut --sortie data/controle
```

Pour mesurer la qualité des contrôles, sur un jeu avec erreurs injectées :

```bash
python phase0_construction_donnees/construire_donnees.py --sortie data/brut_erreurs --erreurs
python phase1_extraction_controle/extraire_et_controler.py --source data/brut_erreurs --sortie data/controle_erreurs
python phase1_extraction_controle/evaluer_controles.py --source data/brut_erreurs --controle data/controle_erreurs
```

Avec Docker : `docker compose run --rm phase1` (lit `data/brut`, écrit `data/controle`).

Options : `--date-extraction AAAA-MM-JJ` (une date après celle-ci est « dans le futur » ; par défaut aujourd'hui),
`--remplacer` (refaire le contrôle dans un dossier existant).

## Résultats

| Fichier ou dossier | Contenu |
|---|---|
| `propre/` | une table par fichier, lignes valides (corrigées si besoin) : c'est l'entrée de la phase 2 |
| `isoles/` | lignes justes mais à traiter à part (retours clients) |
| `quarantaine/` | lignes rejetées, avec la règle, le détail, le fichier et le numéro de ligne d'origine |
| `corrections.csv` | chaque valeur corrigée : avant, après, règle |
| `rapport_qualite.html` | rapport lisible dans un navigateur |
| `resume_par_table.csv`, `resume_par_regle.csv` | les chiffres du rapport |
| `manifeste.json` | date d'extraction, totaux, empreinte SHA-256 de chaque fichier source |
| `evaluation_verite_terrain.csv` | écrit par `evaluer_controles.py` : score par type d'erreur |

## Résultat sur le jeu complet avec erreurs

5 047 567 lignes lues en environ 1 minute. Les 219 erreurs injectées sont bien traitées (100 %), sans fausse alerte.
Sur un jeu propre : aucune ligne rejetée, aucune correction.

## Sécurité

* Les fichiers source sont lus en texte et jamais modifiés : leurs empreintes SHA-256 sont comparées avant et après.
* La phase 1 ne lit jamais `_verite_terrain/` : seul `evaluer_controles.py` l'utilise, pour noter le résultat.
* Écriture uniquement dans `--sortie`, qui ne peut être ni dans la source ni la contenir.
  Un dossier rempli n'est vidé qu'avec `--remplacer` et s'il contient `RESULTAT_PHASE1.txt`.
* Le rapport HTML n'a ni script ni lien externe, et tout texte venant des données est échappé.
* Pas d'accès réseau, pas de commande système, pas d'`eval` : vérifié par `tests/test_securite_phase1.py`.

## Organisation du code

| Fichier | Rôle |
|---|---|
| `extraire_et_controler.py` | point d'entrée, vérification des dossiers |
| `evaluer_controles.py` | comparaison avec la vérité terrain de la phase 0 |
| `controle/schemas.py` | description des tables : colonnes, types, clés, références |
| `controle/normalisation.py` | formats attendus, accents, EAN, conversion des nombres |
| `controle/traitement.py` | lecture, corrections et toutes les règles de contrôle |
| `controle/orchestration.py` | ordre des tables, écriture des résultats |
| `controle/rapport.py` | résumés et rapport HTML |
