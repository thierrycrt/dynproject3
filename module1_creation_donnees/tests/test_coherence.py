"""Le contrôle de cohérence doit valider un jeu sain ET détecter les données corrompues."""
import shutil

import pytest

from controle_coherence import controler, lire

CONTROLES = [f"C{i:02d}" for i in range(1, 12)]


def test_jeu_genere_coherent(jeu):
    r = controler(jeu)
    codes = {c for c, _ in r.resultats}
    assert set(CONTROLES) <= codes
    assert r.ok, {k: v[1:] for k, v in r.resultats.items() if v[1]}


@pytest.fixture
def copie(jeu, tmp_path):
    d = tmp_path / "copie"
    shutil.copytree(jeu, d)
    return d


def _modifier(chemin, fn):
    df = lire(chemin)
    df = fn(df)
    df.to_csv(chemin, sep=";", decimal=",", index=False)


def _ko(rep, code):
    return any(c == code and v[1] > 0 for (c, _), v in rep.resultats.items())


def test_detecte_vente_gonflee(copie):
    f = sorted((copie / "ventes").glob("ventes_lignes_*.csv"))[1]
    _modifier(f, lambda d: d.assign(quantite=d.quantite.where(d.index != 0, d.quantite + 5)))
    r = controler(copie)
    assert _ko(r, "C01") and _ko(r, "C09")


def test_detecte_reception_supprimee(copie):
    f = sorted((copie / "achats").glob("receptions_lignes_*.csv"))[1]
    _modifier(f, lambda d: d[d.num_commande.notna()].iloc[1:])
    r = controler(copie)
    assert _ko(r, "C06") and _ko(r, "C01")


def test_detecte_ug_non_conformes(copie):
    f = sorted((copie / "achats").glob("receptions_lignes_*.csv"))[1]
    _modifier(f, lambda d: d.assign(qte_ug=d.qte_ug.where(~(d.num_commande.notna() & (d.index == d.index[d.num_commande.notna()][0])),
                                                          d.qte_ug + 3)))
    assert _ko(controler(copie), "C08")


def test_detecte_vente_hors_assortiment(copie):
    f = copie / "referentiels" / "assortiment.csv"
    l = lire(sorted((copie / "ventes").glob("ventes_lignes_*.csv"))[0])
    e = lire(sorted((copie / "ventes").glob("ventes_entetes_*.csv"))[0])
    ph = e.set_index("id_ticket").code_pharmacie[l.id_ticket.iat[0]]
    _modifier(f, lambda d: d[~((d.code_pharmacie == ph) & (d.code_produit == l.code_produit.iat[0]))])
    assert _ko(controler(copie), "C10")


def test_controle_par_groupes_equivalent(jeu):
    from controle_coherence import Rapport, lire
    codes = lire(jeu / "referentiels" / "pharmacies.csv").code_pharmacie.tolist()
    r = Rapport()
    for i in range(0, len(codes), 2):
        controler(jeu, set(codes[i:i + 2]), r)
    assert r.ok and len(r.resultats) == len(controler(jeu).resultats)
