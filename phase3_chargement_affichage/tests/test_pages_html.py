"""Tests des 3 pages HTML reprises de la V2 : chiffres, fichiers produits et sécurité."""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess

import duckdb
import pytest

import page_moyenne_ventes_produit
import page_ventes_tg
import page_ventes_tg_globales
from conftest import DOSSIER_PHASE3, DOSSIER_PROJET, sans_message
from pages_html import calculs, rendu
from pages_html.options import ErreurDeChoix, ouvrir_base

DOSSIER_MODELES = DOSSIER_PHASE3 / "pages_html" / "modeles"


@pytest.fixture(scope="module")
def connexion(chaine):
    connexion_lecture = ouvrir_base(chaine["base"])
    yield connexion_lecture
    connexion_lecture.close()


@pytest.fixture(scope="module")
def pharmacie(connexion) -> str:
    return calculs.pharmacie_par_defaut(connexion)


def donnees_de_la_page(chemin) -> dict:
    """Relit le bloc JSON écrit dans la page."""
    html = chemin.read_text(encoding="utf-8")
    bloc = re.search(r'<script id="donnees" type="application/json">(.*?)</script>', html, flags=re.DOTALL)
    return json.loads(bloc.group(1))


# --- Les 3 pages ------------------------------------------------------------------
def test_page_moyenne_ventes_produit(connexion, pharmacie, tmp_path):
    code_produit = calculs.produit_le_plus_mis_en_avant(connexion, pharmacie)
    [chemin] = page_moyenne_ventes_produit.generer(connexion, pharmacie, [code_produit], 52, tmp_path, afficher=sans_message)
    assert chemin.name == f"moyenne_ventes_{code_produit}_{pharmacie}.html"
    fiche = donnees_de_la_page(chemin)["fiche"]
    assert len(fiche["semaines"]) == 52
    assert fiche["indicateurs"]["nombre_diffusions"] > 0
    # Le total de la page = la somme des ventes de la base sur les mêmes semaines.
    total_base = connexion.execute("""
        SELECT SUM(quantite_vendue) FROM fait_ventes_stock_semaine
        WHERE code_pharmacie = ? AND code_produit = ? AND semaine BETWEEN ? AND ?""",
                                   [pharmacie, code_produit, fiche["debut"], fiche["fin"]]).fetchone()[0]
    assert fiche["indicateurs"]["quantite_vendue"] == total_base
    assert sum(mois["quantite_totale"] for mois in fiche["mois"]) == total_base


def test_page_ventes_tg(connexion, pharmacie, tmp_path):
    emplacements = calculs.emplacements_de_la_pharmacie(connexion, pharmacie)
    code_emplacement = emplacements.sort_values("nombre_diffusions")["code_emplacement"].iloc[-1]
    [chemin] = page_ventes_tg.generer(connexion, pharmacie, [code_emplacement], 52, tmp_path, afficher=sans_message)
    donnees = donnees_de_la_page(chemin)
    fiche = donnees["fiche"]
    assert fiche["emplacement"]["code_emplacement"] == code_emplacement
    assert fiche["indicateurs"]["quantite_vendue"] == sum(ligne["quantite_vendue"] for ligne in fiche["par_produit"])
    # Chaque produit a une couleur, les 8 premiers une couleur de la palette.
    assert set(donnees["couleurs"]) == {ligne["code_produit"] for ligne in fiche["par_produit"]}
    assert list(donnees["couleurs"].values())[:8] == rendu.PALETTE[:min(8, len(fiche["par_produit"]))]


def test_page_ventes_tg_globales(connexion, pharmacie, tmp_path):
    chemin = page_ventes_tg_globales.generer(connexion, pharmacie, tmp_path, afficher=sans_message)
    donnees = donnees_de_la_page(chemin)
    assert [periode["nombre_semaines"] for periode in donnees["periodes"]] == [13, 26, 52, 104]
    assert [periode["par_defaut"] for periode in donnees["periodes"]] == [False, False, True, False]
    for periode in donnees["periodes"]:
        performance = periode["performance"]
        # Le CA additionnel global = la somme des mois (chaque gain partagé n'est compté qu'une fois).
        total_des_mois = sum(sum(mois["par_emplacement"].values()) for mois in performance["mensuel"])
        assert total_des_mois == pytest.approx(performance["indicateurs"]["montant_additionnel"], abs=1)


def test_memes_chiffres_que_l_api(connexion, pharmacie):
    """calculs.py est la copie de api/analyses_v2.py : les deux doivent donner les mêmes chiffres."""
    specification = importlib.util.spec_from_file_location("analyses_v2_api", DOSSIER_PROJET / "api" / "analyses_v2.py")
    analyses_api = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(analyses_api)
    code_produit = calculs.produit_le_plus_mis_en_avant(connexion, pharmacie)
    assert calculs.fiche_produit(connexion, pharmacie, code_produit, 52) == \
        analyses_api.fiche_produit(connexion, pharmacie, code_produit, 52)
    assert calculs.performance_parc(connexion, pharmacie, 26) == analyses_api.performance_parc(connexion, pharmacie, 26)


# --- Scripts en ligne de commande ---------------------------------------------------
def test_scripts_en_ligne_de_commande(chaine, tmp_path, capsys):
    options = ["--base", str(chaine["base"]), "--sortie", str(tmp_path)]
    assert page_moyenne_ventes_produit.main(options) == 0
    assert page_ventes_tg.main(options + ["--tous"]) == 0
    assert page_ventes_tg_globales.main(options + ["--toutes"]) == 0
    noms = sorted(chemin.name for chemin in tmp_path.iterdir())
    assert any(nom.startswith("moyenne_ventes_") for nom in noms)
    assert sum(nom.startswith("ventes_tg_PH") for nom in noms) >= 2
    assert sum(nom.startswith("ventes_tg_globales_") for nom in noms) == 3     # 3 pharmacies, sans la pharmacie test


def test_produit_inconnu_ignore(chaine, tmp_path, capsys):
    options = ["--base", str(chaine["base"]), "--sortie", str(tmp_path), "--produit", "PARA9999"]
    assert page_moyenne_ventes_produit.main(options) == 1
    assert "Ignoré" in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []


def test_pharmacie_inconnue_refusee(chaine, tmp_path):
    options = ["--base", str(chaine["base"]), "--sortie", str(tmp_path), "--pharmacie", "PH9999"]
    assert page_ventes_tg_globales.main(options) == 1


# --- Sécurité -----------------------------------------------------------------------
@pytest.mark.parametrize("code_piege", ["PH0001'; DROP TABLE dim_produit; --", "../../etc/passwd", "PARA<script>", ""])
def test_code_piege_refuse(chaine, tmp_path, code_piege):
    options = ["--base", str(chaine["base"]), "--sortie", str(tmp_path), "--produit", code_piege]
    with pytest.raises(SystemExit):
        page_moyenne_ventes_produit.main(options)
    assert list(tmp_path.iterdir()) == []


def test_base_ouverte_en_lecture_seule(connexion):
    with pytest.raises(duckdb.Error):
        connexion.execute("DELETE FROM dim_produit")
    with pytest.raises(duckdb.Error):   # pas d'accès aux fichiers depuis le SQL
        connexion.execute("SELECT * FROM read_csv('/etc/hosts')")


def test_refuse_un_fichier_qui_n_est_pas_une_base(tmp_path):
    faux = tmp_path / "notes.txt"
    faux.write_text("pas une base", encoding="utf-8")
    with pytest.raises(ErreurDeChoix):
        ouvrir_base(faux)
    with pytest.raises(ErreurDeChoix):
        ouvrir_base(tmp_path / "absente.duckdb")


def test_libelle_piege_reste_du_texte(connexion, pharmacie, tmp_path):
    """Un libellé contenant du HTML ne peut pas fermer le bloc de données ni s'exécuter."""
    code_produit = calculs.produit_le_plus_mis_en_avant(connexion, pharmacie)
    fiche = calculs.fiche_produit(connexion, pharmacie, code_produit, 52)
    fiche["produit"]["libelle"] = "</script><script>alert('piège')</script>"
    chemin = rendu.page_moyenne_ventes_produit(fiche, "<b>Pharmacie</b>", tmp_path / "piege.html")
    html = chemin.read_text(encoding="utf-8")
    assert "alert('piège')" not in html
    assert "<b>Pharmacie</b>" not in html
    assert donnees_de_la_page(chemin)["fiche"]["produit"]["libelle"] == fiche["produit"]["libelle"]


def test_pages_sans_ressource_exterieure_et_sans_innerhtml():
    for fichier in DOSSIER_MODELES.iterdir():
        texte = fichier.read_text(encoding="utf-8")
        # Seule adresse permise : l'espace de noms SVG (ce n'est pas un téléchargement).
        adresses = set(re.findall(r"https?://[^\s\"'`)]+", texte)) - {"http://www.w3.org/2000/svg"}
        assert adresses == set(), f"adresse extérieure dans {fichier.name} : {adresses}"
        assert "innerHTML" not in texte and "outerHTML" not in texte and "eval(" not in texte, fichier.name
        if fichier.suffix == ".j2":
            assert "Content-Security-Policy" in texte and "default-src 'none'" in texte, fichier.name
            assert "| safe" not in texte and "|safe" not in texte, fichier.name


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js absent")
def test_javascript_sans_erreur_de_syntaxe(tmp_path):
    """Chaque page = outils communs + script de la page : on vérifie la syntaxe de l'ensemble."""
    outils = (DOSSIER_MODELES / "outils_pages.js").read_text(encoding="utf-8")
    for nom in ("moyenne_ventes_produit.js", "ventes_tg.js", "ventes_tg_globales.js"):
        assemblage = tmp_path / nom
        assemblage.write_text(outils + "\n" + (DOSSIER_MODELES / nom).read_text(encoding="utf-8"), encoding="utf-8")
        resultat = subprocess.run(["node", "--check", str(assemblage)], capture_output=True, text=True, check=False)
        assert resultat.returncode == 0, resultat.stderr
