"""Tests des outils de normalisation et de validation."""
from __future__ import annotations

import pandas as pd
import pytest

from controle.normalisation import cle_de_comparaison, ean13_valide, ecriture_de_reference, en_nombre, est_au_format


def test_cle_de_comparaison():
    assert cle_de_comparaison("  Soins   VISAGE ") == "soins visage"
    assert cle_de_comparaison("Avène") == cle_de_comparaison("AVENE")


def test_ecriture_la_plus_frequente_gagne():
    valeurs = pd.Series(["Avène"] * 5 + ["AVENE", "avène"])
    reference = ecriture_de_reference(valeurs)
    assert reference["avene"] == "Avène"


@pytest.mark.parametrize("code, attendu", [
    ("4006381333931", True), ("4006381333932", False), ("400638133393", False), ("40063813339a1", False),
])
def test_ean13(code, attendu):
    assert ean13_valide(code) is attendu


@pytest.mark.parametrize("valeur, type_colonne, attendu", [
    ("PARA0001", "code", True), ("para0001", "code", False), ("12", "entier", True), ("deux", "entier", False),
    ("-3", "entier", True), ("12,5", "decimal", True), ("12.5", "decimal", False), ("2025-02-28", "date", True),
    ("2025-02-30", "date", False), ("25/02/2025", "date", False), ("09:05", "heure", True), ("25:00", "heure", False),
    ("True", "booleen", True), ("oui", "booleen", False), ("n'importe quoi", "texte", True),
])
def test_formats(valeur, type_colonne, attendu):
    assert bool(est_au_format(pd.Series([valeur]), type_colonne).iloc[0]) is attendu


def test_en_nombre():
    assert en_nombre(pd.Series(["12,5", "-3", "deux"])).tolist()[:2] == [12.5, -3.0]
    assert pd.isna(en_nombre(pd.Series(["deux"])).iloc[0])
