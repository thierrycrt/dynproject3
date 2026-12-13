"""Règles de contrôle, table par table.

Chaque table passe les contrôles dans cet ordre (une ligne n'a qu'un seul motif de rejet : le premier trouvé) :
  1. STRUCTURE  : ligne illisible (mauvais nombre de colonnes)           -> à la lecture du fichier
  2. DOUBLON    : ligne exportée deux fois à l'identique                  -> DOUBLON_EXACT
  3. TECHNIQUE  : champ obligatoire vide, format invalide, EAN faux
  4. DOUBLON    : même identifiant (clé primaire), puis même identifiant métier (EAN),
                  puis même texte normalisé (accents, casse, espaces, ponctuation ignorés)
  5. METIER     : quantités négatives, dates futures, stock négatif, incohérences
  6. REFERENCE  : produit absent du catalogue, ticket ou commande inconnus...

Dans les conditions SQL, « ligne » désigne la ligne contrôlée.
« $date_extraction » est la date de l'extraction : une date après elle est une date future.

Faux positifs évités volontairement :
  * une ligne de vente à 0 € (geste commercial, produit offert) est correcte si le calcul du montant est juste ;
  * une réception sans quantité facturée mais avec des unités gratuites (dotation) est correcte ;
  * une réception à 0 avec un motif de rupture fournisseur est correcte (c'est un manquant) ;
  * une date de livraison PRÉVUE dans le futur est normale (commande en cours).
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Regle:
    code: str
    famille: str        # TECHNIQUE, METIER ou REFERENCE
    motif: str          # phrase courte, lisible dans le rapport qualité
    condition: str      # condition SQL vraie quand la ligne est en erreur


@dataclass
class ConfigurationTable:
    table: str                                  # table finale (schema.sql)
    dossier: str                                # dossier du jeu raw
    motif_fichier: str                          # nom ou motif des fichiers CSV
    identifiants_metier: list = field(default_factory=list)   # autres identifiants uniques (ex. EAN)
    cle_texte: str | None = None                # expression SQL du texte à comparer après normalisation
    colonnes_harmonisees: list = field(default_factory=list)  # colonnes ramenées à leur écriture la plus courante
    regles_techniques: list = field(default_factory=list)
    regles_metier: list = field(default_factory=list)
    references: list = field(default_factory=list)
    facultatif: bool = False                    # fichier absent accepté (ex. vérité terrain sans anomalies)
    controle_doublons: bool = True              # False pour un journal où deux lignes identiques sont normales


def _date_future(colonne: str) -> Regle:
    return Regle("DATE_FUTURE", "METIER", f"{colonne} postérieure à la date d'extraction",
                 f"ligne.{colonne} > $date_extraction")


def _existe(table: str, jointure: str) -> str:
    return f"NOT EXISTS (SELECT 1 FROM {table} parent WHERE {jointure})"


PRODUIT_AU_CATALOGUE = Regle("PRODUIT_HORS_CATALOGUE", "REFERENCE", "produit absent du catalogue",
                             _existe("produits", "parent.code_produit = ligne.code_produit"))
PHARMACIE_CONNUE = Regle("PHARMACIE_INCONNUE", "REFERENCE", "pharmacie inconnue",
                         _existe("pharmacies", "parent.code_pharmacie = ligne.code_pharmacie"))
FOURNISSEUR_CONNU = Regle("FOURNISSEUR_INCONNU", "REFERENCE", "fournisseur inconnu",
                          _existe("fournisseurs", "parent.code_fournisseur = ligne.code_fournisseur"))
PRODUIT_REFERENCE_EN_PHARMACIE = Regle(
    "PRODUIT_NON_REFERENCE", "REFERENCE", "produit non référencé dans cette pharmacie",
    _existe("assortiment", "parent.code_pharmacie = ligne.code_pharmacie AND parent.code_produit = ligne.code_produit"))

# Calcul de la clé de contrôle d'un code EAN-13.
EAN_VALIDE = """(regexp_full_match(ligne.ean13, '[0-9]{13}') AND
    (10 - list_sum([CAST(substr(ligne.ean13, position, 1) AS INTEGER) * (CASE WHEN position % 2 = 0 THEN 3 ELSE 1 END)
                    FOR position IN range(1, 13)]) % 10) % 10 = CAST(substr(ligne.ean13, 13, 1) AS INTEGER))"""


TABLES = [
    ConfigurationTable(
        "fournisseurs", "referentiels", "fournisseurs.csv",
        cle_texte="normaliser(ligne.raison_sociale)",
        regles_metier=[
            Regle("VALEUR_INCONNUE", "METIER", "type de fournisseur inconnu",
                  "ligne.type_fournisseur NOT IN ('LABORATOIRE', 'GROSSISTE')"),
            Regle("VALEUR_HORS_BORNES", "METIER", "délai de livraison nul ou négatif", "ligne.delai_livraison_jours <= 0"),
        ]),
    ConfigurationTable(
        "pharmacies", "referentiels", "pharmacies.csv",
        cle_texte="normaliser(ligne.nom || ' ' || ligne.code_postal || ' ' || ligne.ville)",
        regles_metier=[
            Regle("VALEUR_INCONNUE", "METIER", "taille de pharmacie inconnue",
                  "ligne.taille NOT IN ('petite', 'moyenne', 'grande')"),
            Regle("VALEUR_HORS_BORNES", "METIER", "nombre de têtes de gondole hors bornes",
                  "ligne.nb_tetes_gondole NOT BETWEEN 1 AND 20"),
        ],
        references=[Regle("FOURNISSEUR_INCONNU", "REFERENCE", "grossiste principal inconnu",
                          _existe("fournisseurs", "parent.code_fournisseur = ligne.grossiste_principal"))]),
    ConfigurationTable(
        "produits", "referentiels", "produits.csv",
        identifiants_metier=[["ean13"]],
        cle_texte="normaliser(ligne.marque || ' ' || ligne.libelle || ' ' || coalesce(ligne.contenance, ''))",
        colonnes_harmonisees=["categorie", "marque"],
        regles_techniques=[Regle("EAN_INVALIDE", "TECHNIQUE", "code EAN-13 invalide (clé de contrôle fausse)",
                                 f"ligne.ean13 IS NOT NULL AND NOT {EAN_VALIDE}")],
        regles_metier=[Regle("PRIX_INVALIDE", "METIER", "prix d'achat ou de vente nul ou négatif",
                             "ligne.prix_achat_ht <= 0 OR ligne.prix_public_conseille_ttc <= 0"),
                       Regle("VALEUR_HORS_BORNES", "METIER", "conditionnement nul ou négatif", "ligne.conditionnement <= 0")],
        references=[Regle("FOURNISSEUR_INCONNU", "REFERENCE", "laboratoire inconnu",
                          _existe("fournisseurs", "parent.code_fournisseur = ligne.code_laboratoire"))]),
    ConfigurationTable(
        "assortiment", "referentiels", "assortiment.csv",
        regles_metier=[Regle("VALEUR_INCONNUE", "METIER", "canal d'achat inconnu",
                             "ligne.canal NOT IN ('DIRECT_LABO', 'GROSSISTE')"),
                       Regle("STOCK_NEGATIF", "METIER", "stock cible négatif", "ligne.stock_cible_initial < 0")],
        references=[PHARMACIE_CONNUE, PRODUIT_AU_CATALOGUE,
                    Regle("FOURNISSEUR_INCONNU", "REFERENCE", "fournisseur habituel inconnu",
                          _existe("fournisseurs", "parent.code_fournisseur = ligne.code_fournisseur_habituel"))]),
    ConfigurationTable(
        "tarifs_vente", "referentiels", "tarifs_vente.csv",
        regles_metier=[Regle("PRIX_INVALIDE", "METIER", "prix de vente nul ou négatif", "ligne.prix_vente_ttc <= 0")],
        references=[PRODUIT_REFERENCE_EN_PHARMACIE]),
    ConfigurationTable(
        "emplacements", "referentiels", "emplacements.csv",
        regles_metier=[Regle("VALEUR_INCONNUE", "METIER", "type d'emplacement inconnu",
                             "ligne.type_emplacement NOT IN ('TETE_GONDOLE', 'VITRINE')")],
        references=[PHARMACIE_CONNUE]),
    ConfigurationTable(
        "conditions_commerciales", "achats", "conditions_commerciales.csv",
        regles_metier=[Regle("VALEUR_HORS_BORNES", "METIER", "palier ou unités gratuites nuls",
                             "ligne.palier_qte <= 0 OR ligne.ug_par_palier <= 0"),
                       Regle("DATES_INCOHERENTES", "METIER", "date de fin avant la date de début",
                             "ligne.date_fin < ligne.date_debut")],
        references=[FOURNISSEUR_CONNU, PRODUIT_AU_CATALOGUE]),
    ConfigurationTable(
        "ruptures_fournisseurs", "fournisseurs", "ruptures_fournisseurs.csv",
        regles_metier=[Regle("DATES_INCOHERENTES", "METIER", "date de fin avant la date de début",
                             "ligne.date_fin < ligne.date_debut")],
        references=[PRODUIT_AU_CATALOGUE, FOURNISSEUR_CONNU]),
    ConfigurationTable(
        "campagnes", "marketing", "campagnes.csv",
        regles_metier=[Regle("DATES_INCOHERENTES", "METIER", "date de fin avant la date de début",
                             "ligne.date_fin < ligne.date_debut")]),
    ConfigurationTable(
        "diffusions", "marketing", "diffusions.csv",
        regles_metier=[Regle("DATES_INCOHERENTES", "METIER", "date de fin avant la date de début",
                             "ligne.date_fin < ligne.date_debut"),
                       Regle("VALEUR_INCONNUE", "METIER", "type d'emplacement inconnu",
                             "ligne.type_emplacement NOT IN ('TETE_GONDOLE', 'VITRINE')")],
        references=[Regle("EMPLACEMENT_INCONNU", "REFERENCE", "emplacement inconnu",
                          _existe("emplacements", "parent.id_emplacement = ligne.id_emplacement")),
                    PRODUIT_REFERENCE_EN_PHARMACIE,
                    Regle("CAMPAGNE_INCONNUE", "REFERENCE", "campagne inconnue",
                          "ligne.id_campagne IS NOT NULL AND "
                          + _existe("campagnes", "parent.id_campagne = ligne.id_campagne"))]),
    ConfigurationTable(
        "commandes_entetes", "achats", "commandes_entetes_*.csv",
        regles_metier=[_date_future("date_commande"),
                       Regle("DATES_INCOHERENTES", "METIER", "livraison prévue avant la commande",
                             "ligne.date_livraison_prevue <= ligne.date_commande")],
        references=[PHARMACIE_CONNUE, FOURNISSEUR_CONNU]),
    ConfigurationTable(
        "commandes_lignes", "achats", "commandes_lignes_*.csv",
        regles_metier=[Regle("QUANTITE_NEGATIVE", "METIER", "quantité commandée négative", "ligne.qte_commandee < 0"),
                       Regle("QUANTITE_NULLE", "METIER", "quantité commandée nulle", "ligne.qte_commandee = 0"),
                       Regle("QUANTITE_NEGATIVE", "METIER", "unités gratuites prévues négatives", "ligne.qte_ug_prevue < 0"),
                       _date_future("date_commande")],
        references=[Regle("COMMANDE_ABSENTE_OU_REJETEE", "REFERENCE", "entête de commande absente ou rejetée",
                          _existe("commandes_entetes", "parent.num_commande = ligne.num_commande")),
                    PRODUIT_AU_CATALOGUE]),
    ConfigurationTable(
        "receptions_entetes", "achats", "receptions_entetes_*.csv",
        regles_metier=[_date_future("date_reception"),
                       Regle("VALEUR_INCONNUE", "METIER", "type de réception inconnu",
                             "ligne.type_reception NOT IN ('COMMANDE', 'DOTATION_GRATUITE')"),
                       Regle("INCOHERENCE_TYPE", "METIER", "réception de commande sans numéro de commande (ou l'inverse)",
                             "(ligne.type_reception = 'COMMANDE') <> (ligne.num_commande IS NOT NULL)")],
        references=[PHARMACIE_CONNUE, FOURNISSEUR_CONNU,
                    Regle("COMMANDE_ABSENTE_OU_REJETEE", "REFERENCE", "commande inconnue",
                          "ligne.num_commande IS NOT NULL AND "
                          + _existe("commandes_entetes", "parent.num_commande = ligne.num_commande"))]),
    ConfigurationTable(
        "receptions_lignes", "achats", "receptions_lignes_*.csv",
        regles_metier=[
            Regle("QUANTITE_NEGATIVE", "METIER", "quantité négative en réception",
                  "ligne.qte_commandee < 0 OR ligne.qte_recue < 0 OR ligne.qte_ug < 0"),
            Regle("SURLIVRAISON", "METIER", "quantité reçue supérieure à la quantité commandée",
                  "ligne.qte_recue > ligne.qte_commandee"),
            # Faux positif évité : dotation (rien de commandé, unités gratuites) et manquant avec motif sont normaux.
            Regle("RECEPTION_VIDE_SANS_MOTIF", "METIER", "rien reçu, sans motif de manquant ni unités gratuites",
                  "ligne.qte_commandee > 0 AND ligne.qte_recue = 0 AND ligne.qte_ug = 0 AND ligne.motif_ecart IS NULL"),
            Regle("VALEUR_INCONNUE", "METIER", "motif d'écart inconnu",
                  "ligne.motif_ecart NOT IN ('RUPTURE_FOURNISSEUR', 'LIVRAISON_PARTIELLE')"),
            _date_future("date_reception")],
        references=[Regle("RECEPTION_ABSENTE_OU_REJETEE", "REFERENCE", "entête de réception absente ou rejetée",
                          _existe("receptions_entetes", "parent.num_reception = ligne.num_reception")),
                    PRODUIT_AU_CATALOGUE,
                    Regle("LIGNE_COMMANDE_INCONNUE", "REFERENCE", "ligne de commande correspondante introuvable",
                          "ligne.num_commande IS NOT NULL AND " + _existe(
                              "commandes_lignes",
                              "parent.num_commande = ligne.num_commande AND parent.num_ligne = ligne.num_ligne"))]),
    ConfigurationTable(
        "ventes_entetes", "ventes", "ventes_entetes_*.csv",
        regles_metier=[_date_future("date_vente"),
                       Regle("VENTE_JOUR_FERME", "METIER", "vente un dimanche", "dayofweek(ligne.date_vente) = 0"),
                       Regle("MONTANT_NEGATIF", "METIER", "montant de ticket négatif", "ligne.montant_ttc < 0")],
        references=[PHARMACIE_CONNUE]),
    ConfigurationTable(
        "ventes_lignes", "ventes", "ventes_lignes_*.csv",
        regles_metier=[
            Regle("QUANTITE_NULLE", "METIER", "quantité vendue nulle", "ligne.quantite = 0"),
            # Quantité et montant négatifs ensemble : c'est probablement un retour client, à traiter à part.
            Regle("RETOUR_CLIENT", "METIER", "retour client probable (quantité et montant négatifs)",
                  "ligne.quantite < 0 AND ligne.montant_ttc < 0"),
            Regle("QUANTITE_NEGATIVE", "METIER", "quantité négative avec un montant positif : erreur de saisie",
                  "ligne.quantite < 0"),
            _date_future("date_vente"),
            # Faux positif évité : un montant à 0 € est accepté si le calcul est juste (produit offert).
            Regle("MONTANT_INCOHERENT", "METIER", "montant différent de quantité x prix - remise",
                  "abs(ligne.montant_ttc - (ligne.quantite * ligne.prix_unitaire_ttc - ligne.remise_ttc)) > 0.011")],
        references=[
            Regle("TICKET_ABSENT_OU_REJETE", "REFERENCE", "ticket absent ou rejeté",
                  _existe("ventes_entetes", "parent.id_ticket = ligne.id_ticket")),
            Regle("DATE_INCOHERENTE", "REFERENCE", "date de la ligne différente de la date du ticket",
                  "EXISTS (SELECT 1 FROM ventes_entetes parent WHERE parent.id_ticket = ligne.id_ticket "
                  "AND parent.date_vente <> ligne.date_vente)"),
            PRODUIT_AU_CATALOGUE,
            # La pharmacie de la ligne est celle de son ticket.
            Regle("PRODUIT_NON_REFERENCE", "REFERENCE", "produit vendu non référencé dans la pharmacie",
                  "NOT EXISTS (SELECT 1 FROM assortiment parent WHERE parent.code_produit = ligne.code_produit "
                  "AND parent.code_pharmacie = (SELECT ticket.code_pharmacie FROM ventes_entetes ticket "
                  "WHERE ticket.id_ticket = ligne.id_ticket))")]),
    ConfigurationTable(
        "inventaires", "stock", "inventaires_*.csv",
        regles_metier=[Regle("STOCK_NEGATIF", "METIER", "stock négatif à l'inventaire", "ligne.stock < 0"),
                       _date_future("date_inventaire")],
        references=[PRODUIT_REFERENCE_EN_PHARMACIE]),
    ConfigurationTable(
        "mouvements_stock", "stock", "mouvements_stock_*.csv",
        regles_metier=[
            Regle("QUANTITE_NULLE", "METIER", "mouvement de quantité nulle", "ligne.quantite = 0"),
            Regle("VALEUR_INCONNUE", "METIER", "type de mouvement inconnu",
                  "ligne.type_mouvement NOT IN ('RECEPTION', 'UNITES_GRATUITES', 'DOTATION_GRATUITE', 'VENTE', 'DEMARQUE')"),
            Regle("SENS_INCOHERENT", "METIER", "sortie de stock positive ou entrée négative",
                  "(ligne.type_mouvement IN ('VENTE', 'DEMARQUE')) <> (ligne.quantite < 0)"),
            _date_future("date_mouvement")],
        references=[PRODUIT_REFERENCE_EN_PHARMACIE]),
    ConfigurationTable("verite.uplift_diffusions", "_verite_terrain", "uplift_diffusions.csv"),
    ConfigurationTable("verite.ventes_perdues_mensuelles", "_verite_terrain", "ventes_perdues_mensuelles.csv"),
    ConfigurationTable("verite.anomalies_injectees", "_verite_terrain", "anomalies_injectees.csv", facultatif=True,
                       controle_doublons=False),
]
