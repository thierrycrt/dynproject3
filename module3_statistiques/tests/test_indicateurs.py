"""Les indicateurs doivent être exacts : on les recalcule autrement et on compare."""
import duckdb
import pytest

from statistiques.indicateurs import Indicateurs


@pytest.fixture(scope="module")
def indicateurs(base_test):
    objet = Indicateurs(base_test)
    yield objet
    objet.fermer()


def _valeur_sql(base_test, sql):
    connexion = duckdb.connect(str(base_test), read_only=True)
    valeur = connexion.execute(sql).fetchone()[0]
    connexion.close()
    return valeur


def test_synthese_egale_somme_des_tickets(indicateurs, base_test):
    synthese = indicateurs.synthese().iloc[0]
    ca_attendu = _valeur_sql(base_test, "SELECT sum(montant_ttc) FROM ventes_entetes WHERE code_pharmacie <> 'PH0000'")
    assert synthese.ca_ttc == pytest.approx(float(ca_attendu), abs=0.01)
    assert synthese.nb_pharmacies == 3


def test_pharmacie_test_incluse_seulement_sur_demande(base_test):
    avec_test = Indicateurs(base_test, inclure_pharmacie_test=True)
    assert avec_test.synthese().iloc[0].nb_pharmacies == 4
    assert "PH0000" in set(avec_test.pharmacies().code_pharmacie)
    avec_test.fermer()


def test_ca_mensuel_et_categories_coherents(indicateurs):
    ca_total = indicateurs.synthese().iloc[0].ca_ttc
    assert indicateurs.ca_mensuel().ca_ttc.sum() == pytest.approx(ca_total, abs=0.01)
    categories = indicateurs.ca_par_categorie()
    assert categories.ca_ttc.sum() == pytest.approx(ca_total, abs=0.01)
    assert categories.part_ca.sum() == pytest.approx(1, abs=1e-3)


def test_pas_de_vente_le_dimanche_ni_hors_horaires(indicateurs):
    assert set(indicateurs.ventes_par_jour_de_semaine().numero_jour) <= {1, 2, 3, 4, 5, 6}
    heures = indicateurs.tickets_par_heure()
    assert heures.heure.between(9, 19).all()
    assert heures.part_tickets.sum() == pytest.approx(1, abs=1e-3)


def test_classes_abc(indicateurs):
    produits = indicateurs.classes_abc()
    assert produits.part_cumulee.is_monotonic_increasing
    assert produits.part_cumulee.iloc[-1] == pytest.approx(1)
    resume = indicateurs.resume_abc().set_index("classe")
    assert list(resume.index) == ["A", "B", "C"]
    assert resume.loc["A", "part_ca"] >= 0.79
    assert resume.loc["A", "part_produits"] < resume.loc["C", "part_produits"] + resume.loc["B", "part_produits"]


def test_saisonnalite_moyenne_egale_a_un(indicateurs):
    moyennes = indicateurs.saisonnalite_categories().groupby("categorie").indice_saisonnier.mean()
    assert moyennes.between(0.99, 1.01).all()


def test_top_produits_limite_et_controle(indicateurs):
    assert len(indicateurs.top_produits(5)) == 5
    assert indicateurs.top_produits(5).ca_ttc.is_monotonic_decreasing
    for nombre_invalide in (0, 10_000):
        with pytest.raises(ValueError):
            indicateurs.top_produits(nombre_invalide)


def test_stocks_fournisseurs_et_gratuits(indicateurs, base_test):
    stocks = indicateurs.stocks()
    assert (stocks.couverture_jours > 0).all() and stocks.part_references_a_zero.between(0, 1).all()
    fournisseurs = indicateurs.fournisseurs()
    assert fournisseurs.taux_service.between(0, 1).all()
    total_gratuit = _valeur_sql(base_test, "SELECT sum(l.qte_ug) FROM receptions_lignes l JOIN receptions_entetes e "
                                           "USING (num_reception) WHERE e.code_pharmacie <> 'PH0000'")
    assert indicateurs.produits_gratuits().unites.sum() == total_gratuit


def test_comparaison_diffusion(indicateurs):
    comparaison = indicateurs.ventes_pendant_et_hors_diffusion().set_index("periode")
    assert "Hors diffusion" in comparaison.index and "Pendant une tête de gondole" in comparaison.index
    assert (comparaison.loc["Pendant une tête de gondole", "ventes_moyennes_par_jour"]
            > comparaison.loc["Hors diffusion", "ventes_moyennes_par_jour"])
