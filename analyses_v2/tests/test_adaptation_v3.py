"""Tests de l'adaptation V3 -> V2 (adaptation_v3.py et chargement.py) sur un petit jeu construit par la V3.

On vérifie :
  - les tables V2 sont complètes et cohérentes avec l'entrepôt V3 (ventes, manquants, stock, commandes) ;
  - le stock recalculé chaque semaine retrouve les inventaires de la V3 ;
  - les analyses V2 (produit, emplacement, parc) restent cohérentes entre elles ;
  - les codes pharmacie sont vérifiés et les dossiers de la V3 ne sont jamais modifiés.
"""
import hashlib

import duckdb
import pandas as pd
import pytest

from dynproject import adaptation_v3, rupture
from dynproject.chargement import charger_etoile, lister_pharmacies
from dynproject.emplacement import fiche_emplacement
from dynproject.parc import performance_parc
from dynproject.produit import fiche_produit

PHARMACIE = "PH0001"


def lire_entrepot(donnees_v3, table, pharmacie=PHARMACIE):
    chemin = str(donnees_v3 / "entrepot" / "etoile" / f"{table}.parquet")
    with duckdb.connect() as connexion:
        return connexion.execute("SELECT * FROM read_parquet(?) WHERE code_pharmacie = ?", [chemin, pharmacie]).df()


def empreintes(dossier):
    """Empreinte SHA-256 de chaque fichier d'un dossier."""
    return {chemin: hashlib.sha256(chemin.read_bytes()).hexdigest() for chemin in sorted(dossier.rglob("*"))
            if chemin.is_file()}


@pytest.fixture(scope="module")
def etoile(donnees_v3):
    return charger_etoile(PHARMACIE)


# ---------------- tables V2 ----------------
def test_pharmacies_listees(donnees_v3):
    assert lister_pharmacies() == ["PH0000", "PH0001", "PH0002", "PH0003"]


def test_grille_complete_semaines_entieres(etoile):
    ventes = etoile.ventes
    nombre_semaines = ventes["semaine"].nunique()
    assert len(ventes) == len(etoile.produits) * nombre_semaines
    assert (ventes["semaine"].dt.weekday == 0).all()                 # une semaine = son lundi
    assert not ventes.duplicated(["code_produit", "semaine"]).any()


def test_ventes_et_manquants_retrouves(donnees_v3, etoile):
    """Les ventes et les manquants des semaines gardées sont ceux de l'entrepôt."""
    fin = etoile.ventes["semaine"].max() + pd.Timedelta(days=6)
    lignes = lire_entrepot(donnees_v3, "fait_lignes_ventes")
    lignes = lignes[pd.to_datetime(lignes["date_vente"]) <= fin]
    assert etoile.ventes["qte_vendue"].sum() == lignes["quantite"].sum()
    assert etoile.ventes["ca_ttc"].sum() == pytest.approx(lignes["montant_ttc"].sum(), abs=1)
    manquants = lire_entrepot(donnees_v3, "fait_manquants")
    manquants = manquants[pd.to_datetime(manquants["date_manquant"]) <= fin]
    assert manquants["quantite_non_servie"].sum() > 0
    assert etoile.ventes["ventes_perdues"].sum() == manquants["quantite_non_servie"].sum()


def test_demande_et_rupture_comme_en_v2(etoile):
    ventes = etoile.ventes
    assert (ventes["demande"] == ventes["qte_vendue"] + ventes["ventes_perdues"]).all()
    assert (ventes["rupture"] == (ventes["ventes_perdues"] > 0).astype(int)).all()
    assert 0 < ventes["rupture"].mean() < 0.10


def test_stock_recalcule_egal_aux_inventaires(donnees_v3, etoile):
    """Fin de mois un samedi ou un dimanche : le stock de fin de semaine doit égaler l'inventaire."""
    inventaires = lire_entrepot(donnees_v3, "fait_stock_fin_de_mois")
    inventaires["date_inventaire"] = pd.to_datetime(inventaires["date_inventaire"])
    en_fin_de_semaine = inventaires[inventaires["date_inventaire"].dt.weekday >= 5].copy()
    en_fin_de_semaine["semaine"] = (en_fin_de_semaine["date_inventaire"]
                                    - pd.to_timedelta(en_fin_de_semaine["date_inventaire"].dt.weekday, unit="D"))
    comparaison = en_fin_de_semaine.merge(etoile.ventes, on=["code_produit", "semaine"])
    assert len(comparaison) > 0
    assert (comparaison["stock_fin"] == comparaison["quantite_en_stock"]).all()
    assert (etoile.ventes["stock_fin"] >= 0).all()
    assert (etoile.ventes["en_cours_fournisseur"] >= 0).all()


def test_une_commande_par_produit_et_par_semaine(etoile):
    """rupture.py refuse deux commandes d'un produit la même semaine : les lignes sont regroupées."""
    donnees = rupture.charger_donnees(etoile)
    assert not donnees.commandes.duplicated(["semaine_commande", "code_produit"]).any()
    assert etoile.receptions["num_commande"].isin(etoile.commandes["num_commande"]).all()


def test_emplacements_au_format_v2(etoile):
    assert set(etoile.emplacements["type_emplacement"]) <= {"Tête de gondole", "Vitrine"}
    assert etoile.emplacements["id_emplacement"].str.match(r"^(TG|VIT)\d{2}$").all()
    assert set(etoile.diffusions["id_emplacement"]) <= set(etoile.emplacements["id_emplacement"])
    assert etoile.libelle.startswith("PH0001 · ")


# ---------------- sécurité ----------------
@pytest.mark.parametrize("code", ["PH01", "ph0001", "PH0001' OR '1'='1", "../PH0001", "", None])
def test_code_pharmacie_invalide_refuse(donnees_v3, code):
    with pytest.raises(ValueError):
        charger_etoile(code)


def test_pharmacie_absente(donnees_v3):
    with pytest.raises(KeyError):
        charger_etoile("PH0099")


def test_dossiers_v3_jamais_modifies(donnees_v3):
    avant = empreintes(donnees_v3 / "controle") | empreintes(donnees_v3 / "entrepot")
    charger_etoile("PH0002")
    assert empreintes(donnees_v3 / "controle") | empreintes(donnees_v3 / "entrepot") == avant


def test_entrepot_absent(tmp_path):
    with pytest.raises(FileNotFoundError):
        adaptation_v3.lire_tables_pharmacie(PHARMACIE, tmp_path, tmp_path)


# ---------------- analyses V2 sur une pharmacie V3 ----------------
def test_fiche_produit_coherente(etoile):
    f = fiche_produit(etoile, etoile.produit_le_plus_diffuse(), 52)
    assert f["mois"]["qte_vendue_total"].sum() == f["kpi"]["qte_vendue"]
    assert f["mois"]["nb_semaines"].sum() == 52


def test_emplacement_egal_somme_de_ses_produits(etoile):
    for id_emplacement in etoile.emplacements["id_emplacement"]:
        f = fiche_emplacement(etoile, id_emplacement, 52)
        assert f["par_produit"]["qte_vendue"].sum() == f["kpi"]["qte_vendue"]
        assert f["kpi"]["nb_semaines_occupees"] <= f["kpi"]["nb_semaines_produit"]


def test_parc_somme_des_ecrans_egale_total(etoile):
    p = performance_parc(etoile, 52)
    total = p["kpi"]["ca_additionnel"]
    assert p["par_emplacement"]["ca_additionnel"].sum() == pytest.approx(total, abs=1)
    assert p["mensuel"].values.sum() == pytest.approx(total, abs=1)
    assert len(p["par_emplacement"]) == len(etoile.emplacements)


def test_mises_en_avant_font_vendre_plus(etoile):
    """L'effet réel des têtes de gondole (caché dans les ventes) doit ressortir dans la page du parc."""
    p = performance_parc(etoile, 52)
    assert p["kpi"]["ca_additionnel"] > 0
