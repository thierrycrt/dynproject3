"""Injection d'anomalies réalistes dans les CSV raw, comme dans un vrai export de logiciel de pharmacie.

But : donner au module 2 (extraction et contrôle) de vraies erreurs à détecter.

Règles de conception :
  * Les erreurs sont des lignes AJOUTÉES (doublons, copies erronées). Si le module 2 les écarte
    toutes, on retrouve exactement les données propres : c'est vérifiable.
  * Le bruit de texte (accents, espaces, majuscules) modifie la ligne d'origine.
    Le module 2 doit le corriger, pas le rejeter.
  * Des pièges « faux positifs » sont aussi ajoutés : des lignes inhabituelles mais correctes
    (geste commercial à 0 €). Le module 2 ne doit pas les rejeter.
  * Chaque anomalie est notée dans _verite_terrain/anomalies_injectees.csv avec la règle attendue.
"""
from __future__ import annotations

import datetime as dt
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

# Part des lignes candidates touchées, par type d'anomalie (multipliée par l'option --anomalies).
# Pour les copies erronées, les candidates sont les premières lignes de chaque ticket, commande ou réception.
TAUX = {
    "ventes_doublon_exact": 0.008,
    "ventes_retour_client": 0.0006,
    "ventes_quantite_negative": 0.0004,
    "ventes_produit_inconnu": 0.0005,
    "ventes_date_future": 0.0003,
    "ventes_champ_vide": 0.0003,
    "ventes_format_invalide": 0.0003,
    "ventes_geste_commercial": 0.001,
    "tickets_doublon_identifiant": 0.0015,
    "tickets_date_future": 0.0003,
    "commandes_doublon_exact": 0.005,
    "commandes_quantite_negative": 0.01,
    "receptions_doublon_exact": 0.005,
    "receptions_surlivraison": 0.01,
    "receptions_vide_sans_motif": 0.01,
    "mouvements_doublon_exact": 0.004,
    "mouvements_sens_incoherent": 0.0003,
    "inventaires_stock_negatif": 0.0002,
    "produits_bruit_categorie": 0.04,
    "produits_bruit_marque": 0.03,
    "produits_bruit_libelle": 0.03,
    "produits_doublon_ean": 0.01,
    "produits_doublon_texte": 0.01,
    "produits_ean_invalide": 0.003,
}

# Lignes ajoutées : numéro de ligne réservé, pour ne jamais écraser une vraie ligne.
NUMERO_LIGNE_AJOUTEE = {"retour": "90", "negative": "91", "inconnu": "92", "future": "93", "vide": "94",
                        "format": "95", "surlivraison": "900", "vide_sans_motif": "901", "commande_negative": "900"}


def sans_accents(texte: str) -> str:
    """« Crème » devient « Creme »."""
    decompose = unicodedata.normalize("NFKD", texte)
    return "".join(caractere for caractere in decompose if not unicodedata.combining(caractere))


def nombre_fr(valeur: float) -> str:
    """Écrit un montant au format du CSV : 2 décimales, virgule."""
    return f"{valeur:.2f}".replace(".", ",")


def lire_nombre(texte: str) -> float:
    return float(texte.replace(",", "."))


class FichierCsv:
    """Un CSV lu ligne à ligne, sans conversion : le format d'origine est conservé à l'identique."""

    def __init__(self, chemin: Path):
        self.chemin = chemin
        lignes = chemin.read_text(encoding="utf-8").split("\n")
        if lignes and lignes[-1] == "":
            lignes.pop()
        self.entete = lignes[0].split(";")
        self.lignes = [ligne.split(";") for ligne in lignes[1:]]
        self.insertions: dict[int, list[list[str]]] = {}

    def colonne(self, nom: str) -> int:
        return self.entete.index(nom)

    def valeur(self, numero: int, nom: str) -> str:
        return self.lignes[numero][self.colonne(nom)]

    def copie_modifiee(self, numero: int, **modifications: str) -> list[str]:
        copie = list(self.lignes[numero])
        for nom, nouvelle_valeur in modifications.items():
            copie[self.colonne(nom)] = nouvelle_valeur
        return copie

    def inserer_apres(self, numero: int, valeurs: list[str]) -> None:
        self.insertions.setdefault(numero, []).append(valeurs)

    def ajouter_a_la_fin(self, valeurs: list[str]) -> None:
        self.inserer_apres(len(self.lignes) - 1, valeurs)

    def enregistrer(self) -> None:
        sortie = [";".join(self.entete)]
        for numero, valeurs in enumerate(self.lignes):
            sortie.append(";".join(valeurs))
            for ajout in self.insertions.get(numero, []):
                sortie.append(";".join(ajout))
        self.chemin.write_text("\n".join(sortie) + "\n", encoding="utf-8")


class Injecteur:
    def __init__(self, dossier: Path, multiplicateur: float, graine: int):
        self.dossier = Path(dossier)
        self.multiplicateur = multiplicateur
        self.aleatoire = np.random.default_rng(graine)
        self.journal: list[dict] = []

    # ------------------------------------------------------------------ outils
    def _tirage(self, candidats: list[int], type_anomalie: str) -> list[int]:
        """Choisit au hasard des lignes parmi les candidates, selon le taux du type d'anomalie."""
        nombre = int(round(len(candidats) * TAUX[type_anomalie] * self.multiplicateur))
        nombre = min(nombre, len(candidats))
        if nombre == 0:
            return []
        return sorted(self.aleatoire.choice(candidats, size=nombre, replace=False).tolist())

    def _noter(self, table: str, fichier: FichierCsv, cle: str, type_anomalie: str, regle: str, famille: str) -> None:
        self.journal.append({"table_source": table, "fichier": fichier.chemin.name, "cle_metier": cle,
                             "type_anomalie": type_anomalie, "regle_attendue": regle, "famille": famille})

    @staticmethod
    def _date_future(texte_date: str) -> str:
        """Horloge de caisse déréglée : la date est décalée de 4 ans dans le futur."""
        return (dt.date.fromisoformat(texte_date) + dt.timedelta(days=4 * 365)).isoformat()

    def _fichiers(self, dossier: str, table: str) -> list[Path]:
        return sorted((self.dossier / dossier).glob(f"{table}_*.csv"))

    # ------------------------------------------------------------------ ventes
    def ventes(self) -> None:
        for chemin_lignes in self._fichiers("ventes", "ventes_lignes"):
            chemin_entetes = chemin_lignes.with_name(chemin_lignes.name.replace("lignes", "entetes"))
            lignes = FichierCsv(chemin_lignes)
            entetes = FichierCsv(chemin_entetes)
            index_ticket = {valeurs[0]: numero for numero, valeurs in enumerate(entetes.lignes)}
            premieres_lignes = [numero for numero, valeurs in enumerate(lignes.lignes)
                                if valeurs[lignes.colonne("num_ligne")] == "1"]

            # Piège faux positif : geste commercial, la ligne est offerte (montant 0, remise = prix).
            sans_remise = [numero for numero in range(len(lignes.lignes))
                           if lire_nombre(lignes.valeur(numero, "remise_ttc")) == 0]
            lignes_offertes = self._tirage(sans_remise, "ventes_geste_commercial")
            for numero in lignes_offertes:
                montant = lire_nombre(lignes.valeur(numero, "montant_ttc"))
                lignes.lignes[numero][lignes.colonne("remise_ttc")] = nombre_fr(montant)
                lignes.lignes[numero][lignes.colonne("montant_ttc")] = nombre_fr(0)
                ticket = lignes.valeur(numero, "id_ticket")
                numero_entete = index_ticket[ticket]
                montant_ticket = lire_nombre(entetes.valeur(numero_entete, "montant_ttc")) - montant
                remise_ticket = lire_nombre(entetes.valeur(numero_entete, "remise_ttc")) + montant
                entetes.lignes[numero_entete][entetes.colonne("montant_ttc")] = nombre_fr(montant_ticket)
                entetes.lignes[numero_entete][entetes.colonne("remise_ttc")] = nombre_fr(remise_ticket)
                self._noter("ventes_lignes", lignes, f"{ticket}|{lignes.valeur(numero, 'num_ligne')}",
                            "geste_commercial_a_zero_euro", "ACCEPTEE", "PIEGE_FAUX_POSITIF")

            # Les copies erronées partent de lignes normales (pas d'une ligne offerte).
            deja_offertes = set(lignes_offertes)
            premieres_lignes = [numero for numero in premieres_lignes if numero not in deja_offertes]

            # Doublon exact : la même ligne exportée deux fois.
            for numero in self._tirage(list(range(len(lignes.lignes))), "ventes_doublon_exact"):
                lignes.inserer_apres(numero, list(lignes.lignes[numero]))
                cle = f"{lignes.valeur(numero, 'id_ticket')}|{lignes.valeur(numero, 'num_ligne')}"
                self._noter("ventes_lignes", lignes, cle, "doublon_exact", "DOUBLON_EXACT", "DOUBLON")

            # Copies erronées d'une ligne, avec un numéro de ligne réservé.
            erreurs = [
                ("ventes_retour_client", "retour", "RETOUR_CLIENT", "METIER",
                 lambda numero: {"quantite": "-" + lignes.valeur(numero, "quantite"),
                                 "montant_ttc": "-" + lignes.valeur(numero, "montant_ttc")}),
                ("ventes_quantite_negative", "negative", "QUANTITE_NEGATIVE", "METIER",
                 lambda numero: {"quantite": "-" + lignes.valeur(numero, "quantite")}),
                ("ventes_produit_inconnu", "inconnu", "PRODUIT_HORS_CATALOGUE", "REFERENCE",
                 lambda numero: {"code_produit": f"PARX{int(self.aleatoire.integers(1000, 9999))}"}),
                ("ventes_date_future", "future", "DATE_FUTURE", "METIER",
                 lambda numero: {"date_vente": self._date_future(lignes.valeur(numero, "date_vente"))}),
                ("ventes_champ_vide", "vide", "CHAMP_OBLIGATOIRE_VIDE", "TECHNIQUE",
                 lambda numero: {"code_produit": ""}),
                ("ventes_format_invalide", "format", "FORMAT_INVALIDE", "TECHNIQUE",
                 lambda numero: {"quantite": "deux"}),
            ]
            for type_anomalie, suffixe, regle, famille, modifier in erreurs:
                for numero in self._tirage(premieres_lignes, type_anomalie):
                    numero_ligne = NUMERO_LIGNE_AJOUTEE[suffixe]
                    copie = lignes.copie_modifiee(numero, num_ligne=numero_ligne, **modifier(numero))
                    lignes.inserer_apres(numero, copie)
                    self._noter("ventes_lignes", lignes, f"{lignes.valeur(numero, 'id_ticket')}|{numero_ligne}",
                                type_anomalie.replace("ventes_", ""), regle, famille)

            # Ticket exporté deux fois avec une heure différente : même identifiant, contenu différent.
            for numero in self._tirage(list(range(len(entetes.lignes))), "tickets_doublon_identifiant"):
                heure = entetes.valeur(numero, "heure_vente")
                minutes = (int(heure[:2]) * 60 + int(heure[3:5]) + 1) % (24 * 60)
                entetes.inserer_apres(numero, entetes.copie_modifiee(numero, heure_vente=f"{minutes // 60:02d}:{minutes % 60:02d}"))
                self._noter("ventes_entetes", entetes, entetes.valeur(numero, "id_ticket"), "doublon_identifiant",
                            "DOUBLON_IDENTIFIANT", "DOUBLON")
            # Ticket daté dans le futur (horloge de caisse déréglée).
            for numero in self._tirage(list(range(len(entetes.lignes))), "tickets_date_future"):
                identifiant = entetes.valeur(numero, "id_ticket") + "F"
                entetes.inserer_apres(numero, entetes.copie_modifiee(
                    numero, id_ticket=identifiant, date_vente=self._date_future(entetes.valeur(numero, "date_vente"))))
                self._noter("ventes_entetes", entetes, identifiant, "date_future", "DATE_FUTURE", "METIER")
            lignes.enregistrer()
            entetes.enregistrer()

    # ------------------------------------------------------------------ achats
    def achats(self) -> None:
        for chemin in self._fichiers("achats", "commandes_lignes"):
            commandes = FichierCsv(chemin)
            for numero in self._tirage(list(range(len(commandes.lignes))), "commandes_doublon_exact"):
                commandes.inserer_apres(numero, list(commandes.lignes[numero]))
                self._noter("commandes_lignes", commandes,
                            f"{commandes.valeur(numero, 'num_commande')}|{commandes.valeur(numero, 'num_ligne')}",
                            "doublon_exact", "DOUBLON_EXACT", "DOUBLON")
            premieres = [numero for numero, valeurs in enumerate(commandes.lignes) if valeurs[1] == "1"]
            for numero in self._tirage(premieres, "commandes_quantite_negative"):
                numero_ligne = NUMERO_LIGNE_AJOUTEE["commande_negative"]
                commandes.inserer_apres(numero, commandes.copie_modifiee(
                    numero, num_ligne=numero_ligne, qte_commandee="-" + commandes.valeur(numero, "qte_commandee")))
                self._noter("commandes_lignes", commandes, f"{commandes.valeur(numero, 'num_commande')}|{numero_ligne}",
                            "quantite_negative", "QUANTITE_NEGATIVE", "METIER")
            commandes.enregistrer()

        for chemin in self._fichiers("achats", "receptions_lignes"):
            receptions = FichierCsv(chemin)
            for numero in self._tirage(list(range(len(receptions.lignes))), "receptions_doublon_exact"):
                receptions.inserer_apres(numero, list(receptions.lignes[numero]))
                self._noter("receptions_lignes", receptions,
                            f"{receptions.valeur(numero, 'num_reception')}|{receptions.valeur(numero, 'num_ligne')}",
                            "doublon_exact", "DOUBLON_EXACT", "DOUBLON")
            premieres_commandes = [numero for numero, valeurs in enumerate(receptions.lignes)
                                   if valeurs[1] == "1" and valeurs[2] != ""
                                   and int(valeurs[receptions.colonne("qte_commandee")]) > 0]
            surlivraisons = self._tirage(premieres_commandes, "receptions_surlivraison")
            for numero in surlivraisons:
                numero_ligne = NUMERO_LIGNE_AJOUTEE["surlivraison"]
                quantite = int(receptions.valeur(numero, "qte_commandee"))
                receptions.inserer_apres(numero, receptions.copie_modifiee(
                    numero, num_ligne=numero_ligne, qte_recue=str(quantite + 5), motif_ecart=""))
                self._noter("receptions_lignes", receptions, f"{receptions.valeur(numero, 'num_reception')}|{numero_ligne}",
                            "surlivraison", "SURLIVRAISON", "METIER")
            restantes = [numero for numero in premieres_commandes if numero not in set(surlivraisons)]
            for numero in self._tirage(restantes, "receptions_vide_sans_motif"):
                numero_ligne = NUMERO_LIGNE_AJOUTEE["vide_sans_motif"]
                receptions.inserer_apres(numero, receptions.copie_modifiee(
                    numero, num_ligne=numero_ligne, qte_recue="0", qte_ug="0", motif_ecart=""))
                self._noter("receptions_lignes", receptions, f"{receptions.valeur(numero, 'num_reception')}|{numero_ligne}",
                            "reception_vide_sans_motif", "RECEPTION_VIDE_SANS_MOTIF", "METIER")
            receptions.enregistrer()

    # ------------------------------------------------------------------ stock
    def stock(self) -> None:
        for chemin in self._fichiers("stock", "mouvements_stock"):
            mouvements = FichierCsv(chemin)
            for numero in self._tirage(list(range(len(mouvements.lignes))), "mouvements_doublon_exact"):
                mouvements.inserer_apres(numero, list(mouvements.lignes[numero]))
                self._noter("mouvements_stock", mouvements, "|".join(mouvements.lignes[numero][:4]),
                            "doublon_exact", "DOUBLON_EXACT", "DOUBLON")
            ventes = [numero for numero, valeurs in enumerate(mouvements.lignes) if valeurs[3] == "VENTE"]
            for numero in self._tirage(ventes, "mouvements_sens_incoherent"):
                positive = mouvements.valeur(numero, "quantite").lstrip("-")
                mouvements.inserer_apres(numero, mouvements.copie_modifiee(numero, quantite=positive,
                                                                          reference="SAISIE_MANUELLE"))
                self._noter("mouvements_stock", mouvements, "|".join(mouvements.lignes[numero][:4]),
                            "sens_incoherent", "SENS_INCOHERENT", "METIER")
            mouvements.enregistrer()

        fichiers_inventaire = self._fichiers("stock", "inventaires")[1:]   # pas l'inventaire initial
        for chemin in fichiers_inventaire:
            inventaire = FichierCsv(chemin)
            for numero in self._tirage(list(range(len(inventaire.lignes))), "inventaires_stock_negatif"):
                veille = (dt.date.fromisoformat(inventaire.valeur(numero, "date_inventaire")) - dt.timedelta(days=1)).isoformat()
                inventaire.inserer_apres(numero, inventaire.copie_modifiee(numero, date_inventaire=veille, stock="-3"))
                self._noter("inventaires", inventaire,
                            f"{inventaire.valeur(numero, 'code_pharmacie')}|{inventaire.valeur(numero, 'code_produit')}|{veille}",
                            "stock_negatif", "STOCK_NEGATIF", "METIER")
            inventaire.enregistrer()

    # ------------------------------------------------------------------ référentiels
    def referentiels(self) -> None:
        produits = FichierCsv(self.dossier / "referentiels" / "produits.csv")
        tous = list(range(len(produits.lignes)))
        variantes_texte = [
            lambda texte: texte.lower(),
            lambda texte: texte.upper(),
            lambda texte: sans_accents(texte),
            lambda texte: "  " + texte.replace(" ", "  ") + " ",
            lambda texte: texte.replace("-", " ").replace("'", "’"),
        ]
        # Bruit de texte sur la ligne d'origine : le module 2 doit le corriger.
        for colonne, type_anomalie in (("categorie", "produits_bruit_categorie"), ("marque", "produits_bruit_marque")):
            for numero in self._tirage(tous, type_anomalie):
                variante = variantes_texte[int(self.aleatoire.integers(len(variantes_texte)))]
                origine = produits.valeur(numero, colonne)
                nouvelle = variante(origine)
                if nouvelle == origine:
                    continue
                produits.lignes[numero][produits.colonne(colonne)] = nouvelle
                self._noter("produits", produits, produits.valeur(numero, "code_produit"), f"bruit_{colonne}",
                            "CORRECTION", "CORRECTION")
        for numero in self._tirage(tous, "produits_bruit_libelle"):
            origine = produits.valeur(numero, "libelle")
            produits.lignes[numero][produits.colonne("libelle")] = " " + origine.replace(" ", "  ", 1) + "  "
            self._noter("produits", produits, produits.valeur(numero, "code_produit"), "bruit_libelle",
                        "CORRECTION", "CORRECTION")

        # Doublons ajoutés en fin de catalogue, avec un nouveau code produit.
        prochain_code = len(produits.lignes) + 1

        def nouveau_code() -> str:
            nonlocal prochain_code
            code = f"PARA{prochain_code:04d}"
            prochain_code += 1
            return code

        for numero in self._tirage(tous, "produits_doublon_ean"):
            code = nouveau_code()
            produits.ajouter_a_la_fin(produits.copie_modifiee(
                numero, code_produit=code, libelle=sans_accents(produits.valeur(numero, "libelle")).upper()))
            self._noter("produits", produits, code, "doublon_meme_ean", "DOUBLON_IDENTIFIANT_METIER", "DOUBLON")
        for numero in self._tirage(tous, "produits_doublon_texte"):
            code = nouveau_code()
            libelle = sans_accents(produits.valeur(numero, "libelle")).lower().replace(" ", "  ")
            produits.ajouter_a_la_fin(produits.copie_modifiee(numero, code_produit=code, ean13="", libelle=libelle))
            self._noter("produits", produits, code, "doublon_texte_sans_ean", "DOUBLON_TEXTE_NORMALISE", "DOUBLON")
        for numero in self._tirage(tous, "produits_ean_invalide"):
            code = nouveau_code()
            ean = produits.valeur(numero, "ean13")
            ean_faux = ean[:12] + str((int(ean[12]) + 1) % 10)
            produits.ajouter_a_la_fin(produits.copie_modifiee(
                numero, code_produit=code, ean13=ean_faux, libelle=produits.valeur(numero, "libelle") + " format voyage"))
            self._noter("produits", produits, code, "ean_invalide", "EAN_INVALIDE", "TECHNIQUE")
        produits.enregistrer()

        # Fournisseur saisi deux fois sous deux codes, avec une casse et des accents différents.
        fournisseurs = FichierCsv(self.dossier / "referentiels" / "fournisseurs.csv")
        fournisseurs.ajouter_a_la_fin(fournisseurs.copie_modifiee(
            0, code_fournisseur="FRN98", raison_sociale=" " + sans_accents(fournisseurs.valeur(0, "raison_sociale")).upper() + " "))
        self._noter("fournisseurs", fournisseurs, "FRN98", "doublon_texte", "DOUBLON_TEXTE_NORMALISE", "DOUBLON")
        fournisseurs.enregistrer()

        # Pharmacie créée deux fois, et espaces en trop dans un nom.
        pharmacies = FichierCsv(self.dossier / "referentiels" / "pharmacies.csv")
        derniere = len(pharmacies.lignes) - 1
        pharmacies.ajouter_a_la_fin(pharmacies.copie_modifiee(
            derniere, code_pharmacie="PH9999", nom=sans_accents(pharmacies.valeur(derniere, "nom")).lower()))
        self._noter("pharmacies", pharmacies, "PH9999", "doublon_texte", "DOUBLON_TEXTE_NORMALISE", "DOUBLON")
        nom = pharmacies.valeur(derniere, "nom")
        pharmacies.lignes[derniere][pharmacies.colonne("nom")] = nom.replace(" ", "   ") + " "
        self._noter("pharmacies", pharmacies, pharmacies.valeur(derniere, "code_pharmacie"), "bruit_nom",
                    "CORRECTION", "CORRECTION")
        pharmacies.enregistrer()

    # ------------------------------------------------------------------
    def executer(self) -> pd.DataFrame:
        self.referentiels()
        self.ventes()
        self.achats()
        self.stock()
        journal = pd.DataFrame(self.journal, columns=["table_source", "fichier", "cle_metier", "type_anomalie",
                                                      "regle_attendue", "famille"])
        dossier_verite = self.dossier / "_verite_terrain"
        dossier_verite.mkdir(exist_ok=True)
        journal.to_csv(dossier_verite / "anomalies_injectees.csv", sep=";", index=False, encoding="utf-8",
                       lineterminator="\n")
        return journal


def injecter_anomalies(dossier: Path, multiplicateur: float = 1.0, graine: int = 42) -> pd.DataFrame:
    """Ajoute des anomalies dans un jeu raw déjà généré. Renvoie la liste des anomalies injectées."""
    if not 0 < multiplicateur <= 10:
        raise ValueError("le multiplicateur d'anomalies doit être entre 0 et 10")
    if (Path(dossier) / "_verite_terrain" / "anomalies_injectees.csv").exists():
        raise ValueError("ce jeu contient déjà des anomalies : régénère-le avant d'en injecter")
    return Injecteur(dossier, multiplicateur, graine).executer()
