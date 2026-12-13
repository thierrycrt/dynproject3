"""Tests du module 2 : chargement fidèle, contraintes, vues, contrôles, refus des données corrompues."""
import shutil

import duckdb
import pytest

from stockage.ingestion import TABLES, ErreurIngestion, charger
from stockage.verification import verifier

SILENCE = {"journal": lambda *_: None}


def _lignes_csv(raw, dossier, motif):
    n = 0
    for f in (raw / dossier).glob(motif):
        with open(f, encoding="utf-8") as h:
            n += sum(1 for l in h if l.strip()) - 1
    return n


# ---------------- chargement ----------------
def test_toutes_les_lignes_csv_sont_chargees(raw, base):
    con = duckdb.connect(str(base), read_only=True)
    for table, dossier, motif in TABLES:
        assert con.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == _lignes_csv(raw, dossier, motif), table
    con.close()


def test_types_de_colonnes(base):
    con = duckdb.connect(str(base), read_only=True)
    types = dict(con.execute("SELECT table_name || '.' || column_name, data_type FROM information_schema.columns").fetchall())
    con.close()
    assert types["pharmacies.code_postal"] == "VARCHAR"           # garde le 0 initial
    assert types["ventes_entetes.date_vente"] == "DATE"
    assert types["ventes_entetes.heure_vente"] == "TIME"
    assert types["ventes_lignes.montant_ttc"].startswith("DECIMAL")
    assert types["pharmacies.est_pharmacie_test"] == "BOOLEAN"


def test_verite_terrain_isolee_dans_un_schema(base):
    con = duckdb.connect(str(base), read_only=True)
    schemas = dict(con.execute("SELECT table_name, table_schema FROM information_schema.tables").fetchall())
    con.close()
    assert schemas["uplift_diffusions"] == "verite" and schemas["ventes_perdues_mensuelles"] == "verite"


def test_controles_integrite_ok(base):
    res = verifier(base)
    assert len(res) == 7 and all(n == 0 for _, _, n in res), res


def test_vues(base):
    con = duckdb.connect(str(base), read_only=True)
    ca_tickets = con.execute("SELECT sum(montant_ttc) FROM ventes_entetes").fetchone()[0]
    assert con.execute("SELECT sum(montant_ttc) FROM v_lignes_vente").fetchone()[0] == ca_tickets
    assert con.execute("SELECT sum(ca_ttc) FROM v_ventes_jour").fetchone()[0] == ca_tickets
    assert con.execute("SELECT sum(ca_ttc) FROM v_kpi_mensuel_pharmacie").fetchone()[0] == ca_tickets
    assert con.execute("SELECT bool_and(equilibre) FROM v_bilan_stock_mensuel").fetchone()[0]
    nb_jours_diff = con.execute("SELECT sum(date_fin - date_debut + 1) FROM diffusions").fetchone()[0]
    assert con.execute("SELECT sum(nb_diffusions) FROM v_diffusion_jour").fetchone()[0] == nb_jours_diff
    ts = con.execute("SELECT min(taux_service), max(taux_service) FROM v_taux_service_fournisseur").fetchone()
    assert 0 < ts[0] <= ts[1] <= 1
    con.close()


# ---------------- contraintes ----------------
@pytest.fixture
def base_modifiable(base, tmp_path):
    b = tmp_path / "copie.duckdb"
    shutil.copy(base, b)
    con = duckdb.connect(str(b))
    yield con
    con.close()


@pytest.mark.parametrize("sql", [
    "INSERT INTO ventes_entetes SELECT * FROM ventes_entetes LIMIT 1",                       # ticket en double
    "INSERT INTO ventes_lignes SELECT 'INCONNU', 1, code_produit, 1, 1, 0, 1, date_vente FROM ventes_lignes LIMIT 1",
    "UPDATE inventaires SET stock = -1 WHERE rowid = 0",                                       # stock négatif
    "INSERT INTO receptions_lignes SELECT num_reception, 999, NULL, code_produit, 1, 5, 0, NULL, date_reception "
    "FROM receptions_lignes LIMIT 1",                                                          # reçu > commandé
    "INSERT INTO mouvements_stock SELECT date_mouvement, code_pharmacie, code_produit, 'VENTE', 3, NULL "
    "FROM mouvements_stock LIMIT 1",                                                           # vente positive
    "INSERT INTO diffusions SELECT 'X', code_pharmacie, id_emplacement, type_emplacement, 'PARA9999', date_debut, "
    "date_fin, nb_semaines, NULL FROM diffusions LIMIT 1",                                     # produit hors assortiment
])
def test_contraintes_rejettent_donnees_incoherentes(base_modifiable, sql):
    with pytest.raises(duckdb.Error):
        base_modifiable.execute(sql)


def test_controle_detecte_stock_modifie(base_modifiable, tmp_path):
    base_modifiable.execute("UPDATE inventaires SET stock = stock + 1 "
                            "WHERE date_inventaire = (SELECT max(date_inventaire) FROM inventaires) AND rowid = "
                            "(SELECT min(rowid) FROM inventaires WHERE date_inventaire = "
                            "(SELECT max(date_inventaire) FROM inventaires))")
    base_modifiable.close()
    res = dict((c, n) for c, _, n in verifier(tmp_path / "copie.duckdb"))
    assert res["S01"] == 1


# ---------------- refus à l'ingestion ----------------
@pytest.fixture
def raw_copie(raw, tmp_path):
    d = tmp_path / "raw"
    shutil.copytree(raw, d)
    return d


def test_refuse_entete_modifie_sans_laisser_de_base(raw_copie, tmp_path):
    f = raw_copie / "referentiels" / "produits.csv"
    t = f.read_text(encoding="utf-8").replace("prix_achat_ht", "prix_achat", 1)
    f.write_text(t, encoding="utf-8")
    b = tmp_path / "out" / "x.duckdb"
    with pytest.raises(ErreurIngestion):
        charger(raw_copie, b, **SILENCE)
    assert not b.exists() and not list(b.parent.glob("*.construction*"))


def test_refuse_ligne_de_vente_orpheline(raw_copie, tmp_path):
    f = sorted((raw_copie / "ventes").glob("ventes_lignes_*.csv"))[0]
    with open(f, "a", encoding="utf-8") as h:
        h.write("TICKET-FANTOME;1;PARA0001;1;9,9;0,0;9,9;2025-01-02\n")
    with pytest.raises(duckdb.Error):
        charger(raw_copie, tmp_path / "x.duckdb", **SILENCE)
    assert not (tmp_path / "x.duckdb").exists()


def test_refuse_reception_sans_commande(raw_copie, tmp_path):
    f = sorted((raw_copie / "achats").glob("receptions_lignes_*.csv"))[1]
    lignes = f.read_text(encoding="utf-8").splitlines()
    c = lignes[1].split(";")
    c[2] = "CMD-INEXISTANTE"
    f.write_text("\n".join([lignes[0], ";".join(c)] + lignes[2:]) + "\n", encoding="utf-8")
    with pytest.raises(duckdb.Error):
        charger(raw_copie, tmp_path / "x.duckdb", **SILENCE)
