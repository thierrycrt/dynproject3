"""Base finale : types, vues, contraintes de sécurité, erreurs de structure."""
import shutil

import duckdb
import pytest
from conftest import DATE_EXTRACTION, SILENCE

from stockage.ingestion import ErreurIngestion, charger
from stockage.regles import TABLES
from stockage.verification import verifier


def _lignes_csv(dossier_raw, dossier, motif):
    total = 0
    for chemin in (dossier_raw / dossier).glob(motif):
        with open(chemin, encoding="utf-8") as contenu:
            total += sum(1 for ligne in contenu if ligne.strip()) - 1
    return total


def test_jeu_propre_entierement_charge(raw_propre, base_propre):
    connexion = duckdb.connect(str(base_propre), read_only=True)
    for configuration in TABLES:
        if configuration.facultatif:
            continue
        attendu = _lignes_csv(raw_propre, configuration.dossier, configuration.motif_fichier)
        assert connexion.execute(f"SELECT count(*) FROM {configuration.table}").fetchall()[0][0] == attendu
    connexion.close()


def test_types_de_colonnes(base_propre):
    connexion = duckdb.connect(str(base_propre), read_only=True)
    types = dict(connexion.execute("SELECT table_name || '.' || column_name, data_type "
                                   "FROM information_schema.columns WHERE table_schema = 'main'").fetchall())
    connexion.close()
    assert types["pharmacies.code_postal"] == "VARCHAR"           # garde le 0 initial
    assert types["ventes_entetes.date_vente"] == "DATE"
    assert types["ventes_entetes.heure_vente"] == "TIME"
    assert types["ventes_lignes.montant_ttc"].startswith("DECIMAL")
    assert types["pharmacies.est_pharmacie_test"] == "BOOLEAN"


def test_schemas_brut_et_verite_separes(base_propre):
    connexion = duckdb.connect(str(base_propre), read_only=True)
    schemas = connexion.execute("SELECT table_schema, count(*) FROM information_schema.tables "
                                "WHERE table_type = 'BASE TABLE' GROUP BY ALL").fetchall()
    types_brut = connexion.execute("SELECT DISTINCT data_type FROM information_schema.columns "
                                   "WHERE table_schema = 'brut' AND column_name NOT IN ('_ligne', 'nb_colonnes')").fetchall()
    connexion.close()
    assert {schema for schema, _ in schemas} == {"main", "brut", "verite"}
    assert types_brut == [("VARCHAR",)]                            # copie brute : tout en texte


def test_vues(base_propre):
    connexion = duckdb.connect(str(base_propre), read_only=True)
    ca_tickets = connexion.execute("SELECT sum(montant_ttc) FROM ventes_entetes").fetchall()[0][0]
    assert connexion.execute("SELECT sum(montant_ttc) FROM v_lignes_vente").fetchall()[0][0] == ca_tickets
    assert connexion.execute("SELECT sum(ca_ttc) FROM v_ventes_jour").fetchall()[0][0] == ca_tickets
    assert connexion.execute("SELECT sum(ca_ttc) FROM v_kpi_mensuel_pharmacie").fetchall()[0][0] == ca_tickets
    assert connexion.execute("SELECT bool_and(equilibre) FROM v_bilan_stock_mensuel").fetchall()[0][0]
    jours_de_diffusion = connexion.execute("SELECT sum(date_fin - date_debut + 1) FROM diffusions").fetchall()[0][0]
    assert connexion.execute("SELECT sum(nb_diffusions) FROM v_diffusion_jour").fetchall()[0][0] == jours_de_diffusion
    connexion.close()


# ---------------- les contraintes restent un filet de sécurité ----------------
@pytest.fixture
def base_modifiable(base_propre, tmp_path):
    chemin = tmp_path / "copie.duckdb"
    shutil.copy(base_propre, chemin)
    connexion = duckdb.connect(str(chemin))
    yield connexion
    connexion.close()


@pytest.mark.parametrize("sql", [
    "INSERT INTO ventes_entetes SELECT * FROM ventes_entetes LIMIT 1",                       # ticket en double
    "INSERT INTO ventes_lignes SELECT 'INCONNU', 1, code_produit, 1, 1, 0, 1, date_vente FROM ventes_lignes LIMIT 1",
    "UPDATE inventaires SET stock = -1 WHERE rowid = 0",                                       # stock négatif
    "INSERT INTO mouvements_stock SELECT date_mouvement, code_pharmacie, code_produit, 'VENTE', 3, NULL "
    "FROM mouvements_stock LIMIT 1",                                                           # vente positive
])
def test_contraintes_rejettent_donnees_incoherentes(base_modifiable, sql):
    with pytest.raises(duckdb.Error):
        base_modifiable.execute(sql)


def test_controle_detecte_stock_modifie(base_modifiable, tmp_path):
    base_modifiable.execute("UPDATE inventaires SET stock = stock + 1 WHERE rowid = "
                            "(SELECT min(rowid) FROM inventaires WHERE date_inventaire = "
                            "(SELECT max(date_inventaire) FROM inventaires))")
    base_modifiable.close()
    resultats = {code: nombre for code, _, nombre in verifier(tmp_path / "copie.duckdb")}
    assert resultats["S01"] == 1


# ---------------- structure des fichiers ----------------
@pytest.fixture
def raw_copie(raw_propre, tmp_path):
    dossier = tmp_path / "raw"
    shutil.copytree(raw_propre, dossier)
    return dossier


def test_refuse_entete_modifie_sans_laisser_de_base(raw_copie, tmp_path):
    chemin = raw_copie / "referentiels" / "produits.csv"
    chemin.write_text(chemin.read_text(encoding="utf-8").replace("prix_achat_ht", "prix_achat", 1), encoding="utf-8")
    base = tmp_path / "sortie" / "x.duckdb"
    with pytest.raises(ErreurIngestion):
        charger(raw_copie, base, date_extraction=DATE_EXTRACTION, **SILENCE)
    assert not base.exists() and not list(base.parent.glob("*.construction*"))


def test_ligne_orpheline_mise_en_quarantaine(raw_copie, tmp_path):
    chemin = sorted((raw_copie / "ventes").glob("ventes_lignes_*.csv"))[0]
    with open(chemin, "a", encoding="utf-8") as contenu:
        contenu.write("TICKET-FANTOME;1;PARA0001;1;9,9;0,0;9,9;2025-01-02\n")
    base = tmp_path / "x.duckdb"
    charger(raw_copie, base, date_extraction=DATE_EXTRACTION, **SILENCE)
    connexion = duckdb.connect(str(base), read_only=True)
    assert connexion.execute("SELECT code_regle FROM quarantaine").fetchall() == [("TICKET_ABSENT_OU_REJETE",)]
    connexion.close()
