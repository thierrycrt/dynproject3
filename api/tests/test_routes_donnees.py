"""Tests des routes de lecture : format, filtres, cohérence avec le tableau de bord."""
from __future__ import annotations

import duckdb
import pytest

from affichage import requetes as requetes_tableau
from affichage.requetes import Filtres

ROUTES_DE_LECTURE = [
    "/api/v1/etat", "/api/v1/pharmacies", "/api/v1/produits", "/api/v1/ventes/indicateurs",
    "/api/v1/ventes/mensuelles", "/api/v1/ventes/categories", "/api/v1/ventes/pharmacies",
    "/api/v1/produits/abc/PH0001", "/api/v1/saisonnalite", "/api/v1/mises-en-avant/effet",
    "/api/v1/achats/unites-gratuites", "/api/v1/achats/fournisseurs", "/api/v1/stock/mensuel", "/api/v1/qualite",
]


@pytest.mark.parametrize("route", ROUTES_DE_LECTURE)
def test_chaque_route_repond(client, lecture, route):
    reponse = client.get(route, headers=lecture)
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()


def test_sante_sans_cle(client):
    assert client.get("/api/v1/sante").json() == {"statut": "ok", "version": "1.0.0", "cleObligatoire": True}


def test_champs_en_camel_case_pour_angular(client, lecture):
    indicateurs = client.get("/api/v1/ventes/indicateurs", headers=lecture).json()
    assert {"chiffreAffairesTtc", "panierMoyenTtc", "tauxDeMarge", "nombreTickets"} <= set(indicateurs)
    assert not any("_" in nom for nom in indicateurs)
    effet = client.get("/api/v1/mises-en-avant/effet", headers=lecture).json()
    assert {"parExposition", "tetesDeGondoleParCategorie"} == set(effet)


def test_memes_chiffres_que_le_tableau_de_bord(client, lecture, dossier_donnees):
    """L'API et le tableau de bord utilisent les mêmes requêtes : les chiffres sont égaux."""
    api = client.get("/api/v1/ventes/indicateurs", params={"pharmacies": ["PH0001", "PH0002"], "moisDebut": "2025-03",
                                                           "moisFin": "2025-08"}, headers=lecture).json()
    connexion = duckdb.connect(str(dossier_donnees / "dynproject3.duckdb"), read_only=True)
    tableau = requetes_tableau.indicateurs(connexion, Filtres(("PH0001", "PH0002"), "2025-03", "2025-08"))
    connexion.close()
    assert api["chiffreAffairesTtc"] == pytest.approx(tableau["chiffre_affaires_ttc"], abs=0.01)
    assert api["nombreTickets"] == tableau["nombre_tickets"]


def test_par_defaut_sans_la_pharmacie_test(client, lecture):
    par_pharmacie = client.get("/api/v1/ventes/pharmacies", headers=lecture).json()
    assert "PH0000" not in {ligne["codePharmacie"] for ligne in par_pharmacie}


def test_filtre_periode(client, lecture):
    mois = client.get("/api/v1/ventes/mensuelles", params={"moisDebut": "2025-04", "moisFin": "2025-06"},
                      headers=lecture).json()
    assert [ligne["mois"] for ligne in mois] == ["2025-04", "2025-05", "2025-06"]


def test_pagination(client, lecture):
    premiere = client.get("/api/v1/produits", params={"page": 1, "taillePage": 7}, headers=lecture).json()
    deuxieme = client.get("/api/v1/produits", params={"page": 2, "taillePage": 7}, headers=lecture).json()
    assert len(premiere["elements"]) == 7 and premiere["total"] == 300
    assert premiere["elements"][0]["codeProduit"] != deuxieme["elements"][0]["codeProduit"]
    classe_a = client.get("/api/v1/produits/abc/PH0001", params={"classe": "A"}, headers=lecture).json()
    assert {produit["classeAbc"] for produit in classe_a["elements"]} == {"A"}


def test_pharmacie_inconnue(client, lecture):
    reponse = client.get("/api/v1/produits/abc/PH9999", headers=lecture)
    assert reponse.status_code == 404
    assert reponse.headers["content-type"].startswith("application/problem+json")


@pytest.mark.parametrize("route, parametres", [
    ("/api/v1/ventes/indicateurs", {"pharmacies": "PH0001' OR 1=1 --"}),
    ("/api/v1/ventes/indicateurs", {"moisDebut": "2025-13"}),
    ("/api/v1/ventes/indicateurs", {"moisDebut": "2025-09", "moisFin": "2025-02"}),
    ("/api/v1/produits", {"taillePage": 5000}),
    ("/api/v1/produits", {"page": 0}),
    ("/api/v1/produits/abc/PH0001", {"classe": "D"}),
    ("/api/v1/achats/unites-gratuites", {"annee": 1500}),
])
def test_parametres_refuses(client, lecture, route, parametres):
    reponse = client.get(route, params=parametres, headers=lecture)
    assert reponse.status_code == 422
    assert reponse.json()["title"] == "Paramètre invalide"


def test_texte_piege_dans_la_categorie(client, lecture):
    """Une catégorie qui ressemble à du SQL est un simple texte : aucun résultat, aucune erreur."""
    reponse = client.get("/api/v1/produits", params={"categorie": "x' OR '1'='1"}, headers=lecture)
    assert reponse.status_code == 200
    assert reponse.json()["total"] == 0
