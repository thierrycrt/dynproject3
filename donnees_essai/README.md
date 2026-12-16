# Jeux d'essai des tests

Petits jeux de données brutes, déjà faits, utilisés par les tests des phases 1, 2, 3 et de l'API.
Ils remplacent la phase 0, retirée du projet.

| Archive | Utilisée par | Contenu |
|---|---|---|
| `phase1_propre.tar.xz` | tests de la phase 1 | 2 pharmacies + test, 300 produits (200 par pharmacie), année 2025, sans erreur |
| `phase1_erreurs.tar.xz` | tests de la phase 1 | même jeu, erreurs injectées ×2 (graine 11), avec le journal des erreurs |
| `phase2.tar.xz` | tests de la phase 2 | 6 pharmacies + test, 2024 et 2025, erreurs injectées (graine 5) |
| `phase3.tar.xz` | tests de la phase 3 | 3 pharmacies + test, année 2025, erreurs injectées (graine 3) |
| `api.tar.xz` | tests de l'API | 3 pharmacies + test, année 2025, erreurs injectées (graine 4) |
| `api_petite_chaine.tar.xz` | test de la chaîne lancée par l'API | 2 pharmacies + test, 200 produits, janvier à juin 2025, erreurs (graine 42) |

* Construits une fois avec l'ancienne phase 0 (commit `b6a1b21`), avec les réglages des anciens tests :
  les tests gardent les mêmes chiffres.
* `empreintes.sha256` : empreinte de chaque archive, vérifiée avant chaque décompression.
* `donnees_essai.py` : `installer_jeu(nom, dossier)` décompresse un jeu (fichiers et dossiers seulement,
  jamais hors du dossier de destination).
* Taille totale : environ 4 Mo.
