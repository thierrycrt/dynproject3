"""Tests unitaires : paramètres, calendrier, référentiels, pharmacie test, reproductibilité."""
import datetime as dt
import hashlib

import numpy as np
import pandas as pd
import pytest
from conftest import CFG_TEST

from controle_coherence import lire, lire_mois
from generateur import referentiels as ref
from generateur.calendrier import construire_calendrier, jours_feries, paques
from generateur.config import Config
from generateur.generer import generer


# ---------------- configuration ----------------
@pytest.mark.parametrize("kw", [dict(n_pharmacies=-1), dict(n_assortiment=3000), dict(tg_min=5, tg_max=2),
                                dict(date_debut=dt.date(2026, 1, 1), date_fin=dt.date(2025, 1, 1)),
                                dict(taille_lot=0), dict(n_pharmacies=0, avec_pharmacie_test=False)])
def test_config_refuse_parametres_invalides(kw):
    with pytest.raises(ValueError):
        Config(**kw)


def test_config_par_defaut_conforme_au_cahier_des_charges():
    c = Config()
    assert (c.n_pharmacies, c.n_produits, c.n_assortiment, c.tg_min, c.tg_max) == (20, 2000, 1500, 3, 8)
    assert c.n_jours == 730


# ---------------- calendrier ----------------
def test_paques_et_feries():
    assert paques(2025) == dt.date(2025, 4, 20)
    assert paques(2026) == dt.date(2026, 4, 5)
    f = jours_feries(2025)
    assert len(f) == 11 and dt.date(2025, 6, 9) in f      # lundi de Pentecôte


def test_dimanches_et_feries_fermes():
    dates, ouvert, _, _ = construire_calendrier(dt.date(2025, 1, 1), 365)
    for d, o in zip(dates, ouvert):
        if d.weekday() == 6 or d in jours_feries(2025):
            assert not o


# ---------------- référentiels ----------------
def test_produits_codes_uniques_et_ean_valides():
    rng = np.random.default_rng(0)
    p = ref.produits(Config(), rng)
    assert len(p) == 2000 and p.code_produit.is_unique and p.ean13.is_unique and p.libelle.is_unique
    for e in p.ean13.sample(200, random_state=0):
        tot = sum(int(c) * (3 if i % 2 else 1) for i, c in enumerate(e[:12]))
        assert int(e[12]) == (10 - tot % 10) % 10
    assert (p.prix_public_conseille_ttc > p.prix_achat_ht).all()
    assert p.code_fournisseur_labo.notna().all()


def test_assortiment_1500_produits_distincts_par_pharmacie():
    rng = np.random.default_rng(1)
    cfg = Config(n_pharmacies=5)
    p = ref.produits(cfg, rng)
    ph = ref.pharmacies(cfg, rng)
    a = ref.assortiments(ph, p, cfg, rng)
    assert a.shape == (6, 1500)
    assert all(len(np.unique(r)) == 1500 for r in a)
    assert len({tuple(r) for r in a}) == 6                  # tirages différents


def test_tetes_de_gondole_entre_3_et_8():
    cfg = Config(n_pharmacies=400)
    ph = ref.pharmacies(cfg, np.random.default_rng(2))
    reelles = ph[~ph.est_pharmacie_test]
    assert reelles.nb_tetes_gondole.between(3, 8).all()
    assert set(reelles.nb_tetes_gondole) == set(range(3, 9))


# ---------------- fichiers produits ----------------
THEMES = ["referentiels", "ventes", "achats", "stock", "marketing", "fournisseurs", "_verite_terrain"]


def test_arborescence_par_themes(jeu):
    for t in THEMES:
        assert (jeu / t).is_dir(), t
    assert list((jeu / "ventes").glob("ventes_lignes_2025-0*.csv"))


def test_ventes_ne_portent_aucune_marque_de_tete_de_gondole(jeu):
    lignes = lire_mois(jeu / "ventes", "ventes_lignes")
    entetes = lire_mois(jeu / "ventes", "ventes_entetes")
    cols = set(lignes.columns) | set(entetes.columns)
    assert not {c for c in cols if any(m in c.lower() for m in ("tg", "gondole", "diffusion", "promo", "vitrine"))}


def test_produits_gratuits_presents(jeu):
    r = lire_mois(jeu / "achats", "receptions_lignes")
    e = lire_mois(jeu / "achats", "receptions_entetes")
    assert r.qte_ug.sum() > 0
    assert (e.type_reception == "DOTATION_GRATUITE").any()
    assert (r.motif_ecart == "RUPTURE_FOURNISSEUR").any()


def test_pharmacie_test_reguliere(jeu):
    mv = lire_mois(jeu / "stock", "mouvements_stock")
    t = mv[mv.code_pharmacie == "PH0000"]
    assert not (t.type_mouvement == "DEMARQUE").any()
    e = lire_mois(jeu / "ventes", "ventes_entetes")
    et = e[e.code_pharmacie == "PH0000"]
    assert (et.mode_paiement == "CB").all() and (et.remise_ttc == 0).all() and (et.nb_lignes <= 2).all()
    r = lire_mois(jeu / "achats", "receptions_lignes")
    assert not r[r.num_reception.str.contains("PH0000")].motif_ecart.eq("LIVRAISON_PARTIELLE").any()
    u = lire(jeu / "_verite_terrain" / "uplift_diffusions.csv")
    d = lire(jeu / "marketing" / "diffusions.csv").merge(u, on="id_diffusion")
    dt_ = d[d.code_pharmacie == "PH0000"]
    assert set(dt_.uplift_reel) <= {2.0, 1.5}
    # produit sans diffusion ni rupture : ventes mensuelles quasi constantes
    l = lire_mois(jeu / "ventes", "ventes_lignes").merge(et[["id_ticket"]], on="id_ticket")
    ruptures = set(lire(jeu / "fournisseurs" / "ruptures_fournisseurs.csv").code_produit)
    calmes = l[~l.code_produit.isin(set(dt_.code_produit) | ruptures)]
    top = calmes.groupby("code_produit").quantite.sum().idxmax()
    par_semaine = (calmes[calmes.code_produit == top].assign(s=lambda x: pd.to_datetime(x.date_vente).dt.isocalendar().week)
                   .groupby("s").quantite.sum())
    assert par_semaine.iloc[1:-1].std() / par_semaine.iloc[1:-1].mean() < 0.25


def test_reproductible(tmp_path):
    def empreinte(d):
        h = hashlib.sha256()
        for f in sorted(d.rglob("*.csv")):
            h.update(f.relative_to(d).as_posix().encode()); h.update(f.read_bytes())
        return h.hexdigest()
    cfg = Config(n_pharmacies=1, n_produits=100, n_assortiment=60, date_debut=dt.date(2025, 3, 1),
                 date_fin=dt.date(2025, 3, 31), seed=9)
    generer(cfg, tmp_path / "a", journal=lambda *_: None)
    generer(cfg, tmp_path / "b", journal=lambda *_: None)
    assert empreinte(tmp_path / "a") == empreinte(tmp_path / "b")
