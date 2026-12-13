"""Phase 2 : rien n'est jeté, toutes les anomalies sont trouvées, aucune ligne correcte n'est rejetée."""
import csv
import hashlib
import shutil

import duckdb
import pytest
from conftest import DATE_EXTRACTION, SILENCE

from stockage.ingestion import charger, rejouer
from stockage.qualite import ecrire_rapport_qualite
from stockage.traitement import creer_macros
from stockage.verification import verifier


def requete(base, sql):
    connexion = duckdb.connect(str(base), read_only=True)
    resultat = connexion.execute(sql).fetchall()
    connexion.close()
    return resultat


# ---------------- normalisation du texte ----------------
@pytest.mark.parametrize("texte_a, texte_b", [
    ("Crème hydratante", "creme  HYDRATANTE "),
    ("La Roche-Posay", "la roche posay"),
    ("L'Oréal", "L’OREAL"),
    ("Corps & hygiène", "corps hygiene"),
    ("Soins visage", "soins visage"),          # espace insécable
])
def test_normalisation_rend_les_variantes_identiques(texte_a, texte_b):
    connexion = duckdb.connect()
    creer_macros(connexion)
    assert connexion.execute("SELECT normaliser(?) = normaliser(?)", [texte_a, texte_b]).fetchall()[0][0]
    connexion.close()


def test_normalisation_garde_les_differences_reelles():
    connexion = duckdb.connect()
    creer_macros(connexion)
    assert not connexion.execute("SELECT normaliser('Crème 50 ml') = normaliser('Crème 100 ml')").fetchall()[0][0]
    assert connexion.execute("SELECT nettoyer('  Pharmacie   du  Centre ')").fetchall()[0][0] == "Pharmacie du Centre"
    connexion.close()


# ---------------- jeu propre : aucun faux positif ----------------
def test_jeu_propre_aucun_rejet_ni_correction(base_propre):
    assert requete(base_propre, "SELECT count(*) FROM quarantaine")[0][0] == 0
    assert requete(base_propre, "SELECT count(*) FROM journal_corrections")[0][0] == 0


@pytest.mark.parametrize("nom_base", ["base_propre", "base_sale"])
def test_controles_integrite_ok(nom_base, request):
    resultats = verifier(request.getfixturevalue(nom_base))
    assert len(resultats) == 9 and all(nombre == 0 for _, _, nombre in resultats), resultats


# ---------------- jeu sale : tout est trouvé, rien n'est perdu ----------------
def test_chaque_anomalie_injectee_est_en_quarantaine_avec_le_bon_motif(base_sale):
    ecarts = requete(base_sale, """
        WITH attendu AS (SELECT table_source, cle_metier, regle_attendue AS code, count(*) AS nombre
                         FROM verite.anomalies_injectees WHERE famille NOT IN ('CORRECTION', 'PIEGE_FAUX_POSITIF')
                         GROUP BY ALL),
             trouve AS (SELECT table_source, cle_metier, code_regle AS code, count(*) AS nombre
                        FROM quarantaine GROUP BY ALL)
        SELECT * FROM attendu FULL JOIN trouve USING (table_source, cle_metier, code)
        WHERE attendu.nombre IS DISTINCT FROM trouve.nombre""")
    assert ecarts == []
    assert requete(base_sale, "SELECT count(DISTINCT code_regle) FROM quarantaine")[0][0] >= 14


def test_rien_n_est_jete(base_sale):
    tables = requete(base_sale, "SELECT table_source, lignes_recues, lignes_acceptees, lignes_en_quarantaine "
                                "FROM v_qualite_tables")
    for table, recues, acceptees, en_quarantaine in tables:
        assert recues == acceptees + en_quarantaine, table


def test_quarantaine_garde_la_ligne_brute_et_sa_position(base_sale, raw_sale):
    fichier, numero_ligne, contenu = requete(
        base_sale, "SELECT fichier, ligne, contenu_brut FROM quarantaine WHERE code_regle = 'RETOUR_CLIENT' LIMIT 1")[0]
    lignes = (raw_sale / fichier).read_text(encoding="utf-8").split("\n")
    assert lignes[numero_ligne - 1] == contenu


def test_corrections_journalisees_et_appliquees(base_sale):
    corrections_attendues = requete(base_sale, "SELECT count(*) FROM verite.anomalies_injectees WHERE famille = 'CORRECTION'")
    assert requete(base_sale, "SELECT count(*) FROM journal_corrections")[0][0] == corrections_attendues[0][0]
    categories = {nom for (nom,) in requete(base_sale, "SELECT DISTINCT categorie FROM produits")}
    assert len(categories) == 13                                   # aucune variante d'écriture ne subsiste


def test_pieges_faux_positifs_acceptes(base_sale):
    pieges = requete(base_sale, "SELECT count(*) FROM verite.anomalies_injectees WHERE famille = 'PIEGE_FAUX_POSITIF'")[0][0]
    assert pieges > 0
    assert requete(base_sale, "SELECT count(*) FROM ventes_lignes WHERE montant_ttc = 0")[0][0] == pieges
    # Les dotations (unités gratuites sans quantité facturée) et les manquants avec motif sont acceptés.
    assert requete(base_sale, "SELECT count(*) FROM v_receptions WHERE type_reception = 'DOTATION_GRATUITE'")[0][0] > 0
    assert requete(base_sale, "SELECT count(*) FROM receptions_lignes WHERE motif_ecart = 'RUPTURE_FOURNISSEUR'")[0][0] > 0


def test_donnees_nettoyees_identiques_au_jeu_propre(base_sale, base_propre):
    connexion = duckdb.connect()
    connexion.execute("ATTACH ? AS sale (READ_ONLY)", [str(base_sale)])
    connexion.execute("ATTACH ? AS propre (READ_ONLY)", [str(base_propre)])
    for table in ["produits", "pharmacies", "fournisseurs", "commandes_lignes", "receptions_lignes", "inventaires",
                  "mouvements_stock", "assortiment"]:
        for premier, second in (("sale", "propre"), ("propre", "sale")):
            ecart = connexion.execute(f"SELECT count(*) FROM (SELECT * FROM {premier}.{table} "
                                      f"EXCEPT ALL SELECT * FROM {second}.{table})").fetchall()[0][0]
            assert ecart == 0, table
    # Ventes : seuls les montants des produits offerts (pièges) diffèrent.
    colonnes = "id_ticket, num_ligne, code_produit, quantite, prix_unitaire_ttc, date_vente"
    assert connexion.execute(f"SELECT count(*) FROM (SELECT {colonnes} FROM sale.ventes_lignes "
                             f"EXCEPT ALL SELECT {colonnes} FROM propre.ventes_lignes)").fetchall()[0][0] == 0
    connexion.close()


# ---------------- copie brute ----------------
def test_copie_brute_fidele_aux_fichiers(base_sale, raw_sale):
    sources = requete(base_sale, "SELECT fichier, nb_lignes, empreinte_sha256 FROM sources")
    assert len(sources) == len(list(raw_sale.rglob("*.csv")))
    for fichier, nb_lignes, empreinte in sources:
        assert hashlib.sha256((raw_sale / fichier).read_bytes()).hexdigest() == empreinte
    fichier = sorted(fichier for fichier, _, _ in sources if fichier.startswith("ventes/ventes_lignes"))[0]
    with open(raw_sale / fichier, encoding="utf-8", newline="") as contenu:
        lignes_du_fichier = [";".join(valeurs) for valeurs in csv.reader(contenu, delimiter=";")][1:]
    lignes_brutes = [ligne for (ligne,) in requete(
        base_sale, f"SELECT concat_ws(';', id_ticket, num_ligne, code_produit, quantite, prix_unitaire_ttc, remise_ttc, "
                   f"montant_ttc, date_vente) FROM brut.ventes_lignes WHERE _fichier = '{fichier}' ORDER BY _ligne")]
    assert lignes_brutes == lignes_du_fichier


def test_rejouer_donne_le_meme_resultat_sans_toucher_au_brut(base_sale, tmp_path):
    copie = tmp_path / "rejeu.duckdb"
    shutil.copy(base_sale, copie)
    rejouer(copie, DATE_EXTRACTION, **SILENCE)
    connexion = duckdb.connect()
    connexion.execute("ATTACH ? AS avant (READ_ONLY)", [str(base_sale)])
    connexion.execute("ATTACH ? AS apres (READ_ONLY)", [str(copie)])
    for table in ["brut.ventes_lignes", "brut.produits", "quarantaine", "main.ventes_lignes", "journal_corrections"]:
        colonnes = "* EXCLUDE (controle_le)" if table == "quarantaine" else "*"
        for premier, second in (("avant", "apres"), ("apres", "avant")):
            ecart = connexion.execute(f"SELECT count(*) FROM (SELECT {colonnes} FROM {premier}.{table} "
                                      f"EXCEPT ALL SELECT {colonnes} FROM {second}.{table})").fetchall()[0][0]
            assert ecart == 0, table
    connexion.close()


# ---------------- cas particuliers ----------------
def test_ligne_illisible_mise_en_quarantaine(raw_propre, tmp_path):
    dossier = tmp_path / "raw"
    shutil.copytree(raw_propre, dossier)
    fichier = sorted((dossier / "ventes").glob("ventes_lignes_*.csv"))[0]
    with open(fichier, "a", encoding="utf-8") as contenu:
        contenu.write("ligne;coupee;en;deux\n")
    base = tmp_path / "base.duckdb"
    charger(dossier, base, date_extraction=DATE_EXTRACTION, **SILENCE)
    assert requete(base, "SELECT code_regle, famille FROM quarantaine") == [("LIGNE_ILLISIBLE", "STRUCTURE")]
    assert all(nombre == 0 for _, _, nombre in verifier(base))


def test_date_au_format_francais_acceptee(raw_propre, tmp_path):
    dossier = tmp_path / "raw"
    shutil.copytree(raw_propre, dossier)
    fichier = dossier / "fournisseurs" / "ruptures_fournisseurs.csv"
    lignes = fichier.read_text(encoding="utf-8").split("\n")
    valeurs = lignes[1].split(";")
    annee, mois, jour = valeurs[3].split("-")
    valeurs[3] = f"{jour}/{mois}/{annee}"
    lignes[1] = ";".join(valeurs)
    fichier.write_text("\n".join(lignes), encoding="utf-8")
    base = tmp_path / "base.duckdb"
    charger(dossier, base, date_extraction=DATE_EXTRACTION, **SILENCE)
    assert requete(base, "SELECT count(*) FROM quarantaine")[0][0] == 0


def test_rapport_qualite(base_sale, tmp_path):
    contenu = ecrire_rapport_qualite(base_sale, tmp_path / "qualite.html").read_text(encoding="utf-8")
    phrase = requete(base_sale, "SELECT phrase FROM v_qualite_resume")[0][0]
    assert "de lignes rejetées" in phrase and "pour doublons" in phrase
    assert phrase.replace("'", "&#x27;") in contenu
    assert "<script" not in contenu.lower() and "http" not in contenu.lower()
