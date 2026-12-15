"""Tests de l'injection d'erreurs."""
from __future__ import annotations

import shutil

import pandas as pd
import pytest

import construire_donnees
from construction.erreurs import FICHIER_JOURNAL, injecter_erreurs

TYPES_ATTENDUS = {"DOUBLON_EXACT", "TICKET_REEXPORTE", "PRODUIT_RECREE", "PHARMACIE_EN_DOUBLE", "FOURNISSEUR_EN_DOUBLE",
                  "VALEUR_MANQUANTE", "TYPE_INVALIDE", "EAN_INVALIDE", "FORMAT_DECIMAL", "ESPACES_CODE",
                  "CASSE_ACCENTS_ESPACES", "RETOUR_CLIENT", "DATE_FUTURE", "PRODUIT_INCONNU", "PRODUIT_OFFERT",
                  "SURLIVRAISON", "STOCK_NEGATIF"}


@pytest.fixture(scope="module")
def jeu_avec_erreurs(jeu_essai, tmp_path_factory):
    """Copie du petit jeu, puis injection des erreurs dans la copie."""
    copie = tmp_path_factory.mktemp("jeu_avec_erreurs") / "jeu"
    shutil.copytree(jeu_essai, copie)
    journal = injecter_erreurs(copie, multiplicateur=1.0, graine=7)
    return copie, journal


def lire_lignes(chemin):
    return chemin.read_text(encoding="utf-8").splitlines()


def test_tous_les_types_presents(jeu_avec_erreurs):
    _dossier, journal = jeu_avec_erreurs
    assert set(journal.type_erreur) == TYPES_ATTENDUS
    assert set(journal.action_attendue) == {"REJETER", "CORRIGER", "ISOLER", "GARDER"}


def test_journal_ecrit(jeu_avec_erreurs):
    dossier, journal = jeu_avec_erreurs
    relu = pd.read_csv(dossier / "_verite_terrain" / FICHIER_JOURNAL, sep=";", keep_default_na=False)
    assert len(relu) == len(journal)
    assert relu.code_erreur.is_unique


def test_on_retrouve_le_jeu_propre(jeu_essai, jeu_avec_erreurs):
    """En défaisant le journal à l'envers, chaque fichier redevient identique à l'original."""
    dossier, journal = jeu_avec_erreurs
    for nom_fichier, erreurs_du_fichier in journal.groupby("fichier"):
        lignes = lire_lignes(dossier / nom_fichier)
        for erreur in reversed(list(erreurs_du_fichier.itertuples())):
            position = lignes.index(erreur.ligne_injectee)
            if erreur.ligne_origine:
                lignes[position] = erreur.ligne_origine        # valeur modifiée : on remet l'origine
            else:
                del lignes[position]                           # ligne ajoutée : on la retire
        assert lignes == lire_lignes(jeu_essai / nom_fichier), nom_fichier


def test_fichiers_non_touches_identiques(jeu_essai, jeu_avec_erreurs):
    dossier, journal = jeu_avec_erreurs
    fichiers_touches = set(journal.fichier)
    for fichier_origine in jeu_essai.rglob("*.csv"):
        relatif = fichier_origine.relative_to(jeu_essai).as_posix()
        if relatif not in fichiers_touches:
            assert fichier_origine.read_bytes() == (dossier / relatif).read_bytes(), relatif


def test_pharmacie_test_jamais_abimee(jeu_avec_erreurs):
    _dossier, journal = jeu_avec_erreurs
    assert not journal.ligne_injectee.str.contains("PH0000").any()


def test_pas_de_double_injection(jeu_avec_erreurs):
    dossier, _journal = jeu_avec_erreurs
    with pytest.raises(ValueError):
        injecter_erreurs(dossier)


def test_multiplicateur(jeu_essai, tmp_path):
    copie = tmp_path / "jeu"
    shutil.copytree(jeu_essai, copie)
    journal_double = injecter_erreurs(copie, multiplicateur=2.0, graine=7)
    assert (journal_double.type_erreur == "DOUBLON_EXACT").sum() == 80


def test_multiplicateur_hors_bornes_refuse(tmp_path):
    with pytest.raises(SystemExit):
        construire_donnees.main(["--sortie", str(tmp_path / "sortie"), "--erreurs", "50"])
    assert not (tmp_path / "sortie").exists()


def test_controle_coherence_refuse_un_jeu_abime(jeu_avec_erreurs):
    import controler_coherence
    dossier, _journal = jeu_avec_erreurs
    assert controler_coherence.main(["--donnees", str(dossier)]) == 2
