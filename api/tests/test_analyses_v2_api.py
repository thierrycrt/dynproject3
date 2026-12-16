"""Tests des routes des pages reprises de la V2 (fiche produit, fiche emplacement, parc, prévision, rupture)."""
from __future__ import annotations

import pytest

RACINE = "/api/v1/analyses-v2"


@pytest.fixture(scope="module")
def produit_diffuse(client, lecture):
    """Le produit le plus mis en avant de PH0001."""
    produits = client.get(f"{RACINE}/produits", params={"pharmacie": "PH0001", "nombre": 5}, headers=lecture).json()
    assert produits[0]["nombreDiffusions"] > 0
    return produits[0]["codeProduit"]


def test_toutes_les_routes_demandent_une_cle(client):
    for route in ("produits", "emplacements", "fiche-produit", "fiche-emplacement", "parc", "prevision",
                  "risques-rupture"):
        assert client.get(f"{RACINE}/{route}", params={"pharmacie": "PH0001"}).status_code == 401, route


def test_fiche_produit_coherente(client, lecture, produit_diffuse):
    reponse = client.get(f"{RACINE}/fiche-produit", params={"pharmacie": "PH0001", "produit": produit_diffuse,
                                                            "semaines": 26}, headers=lecture)
    assert reponse.status_code == 200, reponse.text
    fiche = reponse.json()
    assert len(fiche["semaines"]) == 26
    assert sum(mois["quantiteTotale"] for mois in fiche["mois"]) == fiche["indicateurs"]["quantiteVendue"]
    assert sum(semaine["quantiteVendue"] for semaine in fiche["semaines"]) == fiche["indicateurs"]["quantiteVendue"]
    diffusees = [semaine for semaine in fiche["semaines"] if semaine["statut"] == "diffusee"]
    assert all(semaine["reference"] is not None for semaine in diffusees)
    assert fiche["indicateurs"]["nombreDiffusions"] == len(fiche["diffusions"])


def test_fiche_emplacement_egale_somme_de_ses_produits(client, lecture):
    emplacements = client.get(f"{RACINE}/emplacements", params={"pharmacie": "PH0001"}, headers=lecture).json()
    assert {emplacement["typeEmplacement"] for emplacement in emplacements} <= {"Tête de gondole", "Vitrine"}
    for emplacement in emplacements:
        fiche = client.get(f"{RACINE}/fiche-emplacement", params={
            "pharmacie": "PH0001", "emplacement": emplacement["codeEmplacement"]}, headers=lecture).json()
        assert sum(ligne["quantiteVendue"] for ligne in fiche["parProduit"]) == fiche["indicateurs"]["quantiteVendue"]
        assert fiche["indicateurs"]["nombreSemainesOccupees"] <= fiche["indicateurs"]["nombreSemainesProduit"]


def test_parc_somme_des_emplacements_egale_le_total(client, lecture):
    parc = client.get(f"{RACINE}/parc", params={"pharmacie": "PH0001"}, headers=lecture).json()
    total = parc["indicateurs"]["montantAdditionnel"]
    assert sum(ligne["montantAdditionnel"] for ligne in parc["parEmplacement"]) == pytest.approx(total, abs=1)
    assert sum(sum(mois["parEmplacement"].values()) for mois in parc["mensuel"]) == pytest.approx(total, abs=1)
    assert parc["indicateurs"]["montantAdditionnel"] > 0          # les mises en avant font vendre plus


def test_prevision_vide_si_historique_trop_court(client, lecture):
    """Le jeu d'essai de l'API couvre un an : la phase 2 ne peut pas prévoir (il faut 86 semaines)."""
    reponse = client.get(f"{RACINE}/prevision", params={"pharmacie": "PH0001"}, headers=lecture)
    assert reponse.status_code == 200
    assert reponse.json()["evaluation"] == [] and reponse.json()["produits"] == []


def test_risques_rupture(client, lecture):
    reponse = client.get(f"{RACINE}/risques-rupture", params={"pharmacie": "PH0001", "horizon": 30, "nombre": 10},
                         headers=lecture)
    assert reponse.status_code == 200, reponse.text
    risques = reponse.json()
    assert "rupturesActuelles" in risques["compteurs"] and "ruptureProbable30Jours" in risques["compteurs"]
    probas = [produit["probaRupture30Jours"] for produit in risques["produits"]]
    assert probas == sorted(probas, reverse=True)
    probables = client.get(f"{RACINE}/risques-rupture", params={"pharmacie": "PH0001", "niveau": "probable",
                                                                "nombre": 500}, headers=lecture).json()
    assert len(probables["produits"]) == probables["compteurs"]["ruptureProbable15Jours"]


@pytest.mark.parametrize("route, parametres", [
    ("fiche-produit", {"pharmacie": "PH0001", "produit": "PARA0001' OR '1'='1"}),
    ("fiche-produit", {"pharmacie": "../PH0001", "produit": "PARA0001"}),
    ("fiche-emplacement", {"pharmacie": "PH0001", "emplacement": "PH0002-TG01; DROP"}),
    ("parc", {"pharmacie": "PH0001", "semaines": 500}),
    ("risques-rupture", {"pharmacie": "PH0001", "horizon": 45}),
    ("risques-rupture", {"pharmacie": "PH0001", "niveau": "tout"}),
])
def test_parametres_refuses(client, lecture, route, parametres):
    assert client.get(f"{RACINE}/{route}", params=parametres, headers=lecture).status_code == 422


@pytest.mark.parametrize("route, parametres", [
    ("fiche-produit", {"pharmacie": "PH0099", "produit": "PARA0001"}),
    ("fiche-produit", {"pharmacie": "PH0001", "produit": "PARA9999"}),
    ("fiche-emplacement", {"pharmacie": "PH0001", "emplacement": "PH0002-TG01"}),   # emplacement d'une autre pharmacie
])
def test_inconnus(client, lecture, route, parametres):
    assert client.get(f"{RACINE}/{route}", params=parametres, headers=lecture).status_code == 404
