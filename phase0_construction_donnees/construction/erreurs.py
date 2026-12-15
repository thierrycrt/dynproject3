"""Injection d'erreurs réalistes dans un jeu déjà construit.

Un vrai export de logiciel de pharmacie n'est jamais propre.
Ces erreurs servent à tester la phase 1 (extraction et contrôle).

Deux façons d'abîmer les données :
  * ajouter une ligne (doublon, valeur manquante, retour client...) ;
  * modifier une valeur (casse, espaces, format décimal...).
Chaque erreur est notée dans _verite_terrain/erreurs_injectees.csv,
avec la ligne d'origine et la ligne abîmée : on peut donc retrouver le jeu propre.

Action attendue de la phase 1 :
  REJETER  : la ligne est fausse, elle va en quarantaine ;
  CORRIGER : la valeur est juste mais mal écrite, on la normalise ;
  ISOLER   : la ligne est vraie mais à traiter à part (retour client) ;
  GARDER   : piège, la ligne semble bizarre mais elle est correcte.
"""
from __future__ import annotations

import csv
import datetime as dt
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

from .parametres import CODE_PHARMACIE_TEST

FICHIER_JOURNAL = "erreurs_injectees.csv"


class FichierCsv:
    """Un fichier CSV lu comme du texte : les lignes non touchées restent identiques."""

    def __init__(self, dossier: Path, chemin_relatif: str) -> None:
        self.chemin_relatif = chemin_relatif
        self.chemin = dossier / chemin_relatif
        with self.chemin.open(encoding="utf-8", newline="") as fichier:
            lecteur = csv.reader(fichier, delimiter=";")
            self.colonnes = next(lecteur)
            self.lignes = [ligne for ligne in lecteur]

    def position(self, colonne: str) -> int:
        return self.colonnes.index(colonne)

    def valeur(self, numero_ligne: int, colonne: str) -> str:
        return self.lignes[numero_ligne][self.position(colonne)]

    def enregistrer(self) -> None:
        with self.chemin.open("w", encoding="utf-8", newline="") as fichier:
            ecrivain = csv.writer(fichier, delimiter=";", lineterminator="\n")
            ecrivain.writerow(self.colonnes)
            ecrivain.writerows(self.lignes)


def en_texte(ligne: list[str]) -> str:
    """Ligne CSV sous forme de texte, pour le journal."""
    return ";".join(ligne)


def nombre_en_texte(nombre: float) -> str:
    """12.5 -> '12,5' (format des fichiers)."""
    return str(round(nombre, 2)).replace(".", ",")


def texte_en_nombre(texte: str) -> float:
    return float(texte.replace(",", "."))


def sans_accents(texte: str) -> str:
    decompose = unicodedata.normalize("NFD", texte)
    return "".join(caractere for caractere in decompose if unicodedata.category(caractere) != "Mn")


class Injecteur:
    """Garde les fichiers ouverts, applique les erreurs et tient le journal."""

    def __init__(self, dossier: Path, aleatoire: np.random.Generator, multiplicateur: float) -> None:
        self.dossier = dossier
        self.aleatoire = aleatoire
        self.multiplicateur = multiplicateur
        self.fichiers: dict[str, FichierCsv] = {}
        self.journal: list[dict] = []
        # Lignes déjà abîmées ou copiées : on n'y met pas une deuxième erreur.
        self.lignes_touchees: set[int] = set()

    # ------------------------------------------------------------------
    # Outils
    # ------------------------------------------------------------------
    def fichier(self, chemin_relatif: str) -> FichierCsv:
        if chemin_relatif not in self.fichiers:
            self.fichiers[chemin_relatif] = FichierCsv(self.dossier, chemin_relatif)
        return self.fichiers[chemin_relatif]

    def fichier_au_hasard(self, sous_dossier: str, prefixe: str) -> FichierCsv:
        """Choisit un fichier mensuel au hasard, par exemple ventes/lignes_tickets_2025-06.csv."""
        candidats = sorted((self.dossier / sous_dossier).glob(f"{prefixe}_*.csv"))
        choisi = candidats[int(self.aleatoire.integers(len(candidats)))]
        return self.fichier(f"{sous_dossier}/{choisi.name}")

    def nombre(self, nombre_de_base: int) -> int:
        """Nombre d'erreurs d'un type, selon le multiplicateur."""
        return int(round(nombre_de_base * self.multiplicateur))

    def noter(self, type_erreur: str, famille: str, action: str, fichier: FichierCsv, description: str,
              ligne_origine: list[str] | None, ligne_injectee: list[str]) -> None:
        self.journal.append({
            "code_erreur": f"ERR{len(self.journal) + 1:05d}", "famille": famille, "type_erreur": type_erreur,
            "action_attendue": action, "fichier": fichier.chemin_relatif, "description": description,
            "ligne_origine": en_texte(ligne_origine) if ligne_origine else "", "ligne_injectee": en_texte(ligne_injectee)})

    def ajouter(self, fichier: FichierCsv, nouvelle_ligne: list[str], position: int | None = None) -> None:
        """Insère une ligne, à une position donnée ou au hasard."""
        if position is None:
            position = int(self.aleatoire.integers(len(fichier.lignes) + 1))
        fichier.lignes.insert(position, nouvelle_ligne)
        self.toucher(nouvelle_ligne)

    def toucher(self, ligne: list[str]) -> None:
        """Marque une ligne comme déjà utilisée par une erreur."""
        self.lignes_touchees.add(id(ligne))

    def modifier(self, fichier: FichierCsv, numero_ligne: int, colonne: str, nouvelle_valeur: str) -> tuple[list, list]:
        """Change une valeur et renvoie (ligne d'origine, ligne modifiée)."""
        ligne_origine = list(fichier.lignes[numero_ligne])
        fichier.lignes[numero_ligne][fichier.position(colonne)] = nouvelle_valeur
        self.toucher(fichier.lignes[numero_ligne])
        return ligne_origine, list(fichier.lignes[numero_ligne])

    def lignes_au_hasard(self, fichier: FichierCsv, nombre: int, condition=None) -> list[int]:
        """Numéros de lignes tirés au hasard, sans répétition, parmi celles qui respectent la condition.

        Les lignes de la pharmacie test PH0000 ne sont jamais abîmées : elle reste vérifiable à la main.
        """
        numeros = [numero for numero in range(len(fichier.lignes))
                   if id(fichier.lignes[numero]) not in self.lignes_touchees
                   and not any(valeur.startswith(CODE_PHARMACIE_TEST) for valeur in fichier.lignes[numero])
                   and (condition is None or condition(fichier.lignes[numero]))]
        nombre = min(nombre, len(numeros))
        return sorted(self.aleatoire.choice(numeros, size=nombre, replace=False).tolist()) if nombre else []

    def enregistrer_tout(self) -> pd.DataFrame:
        for fichier in self.fichiers.values():
            fichier.enregistrer()
        journal = pd.DataFrame(self.journal, columns=["code_erreur", "famille", "type_erreur", "action_attendue", "fichier",
                                                      "description", "ligne_origine", "ligne_injectee"])
        journal.to_csv(self.dossier / "_verite_terrain" / FICHIER_JOURNAL, sep=";", index=False, encoding="utf-8")
        return journal

    # ------------------------------------------------------------------
    # Doublons
    # ------------------------------------------------------------------
    def doublons_exacts(self) -> None:
        """La même ligne de vente exportée deux fois, l'une sous l'autre."""
        for _repetition in range(self.nombre(40)):
            fichier = self.fichier_au_hasard("ventes", "lignes_tickets")
            numero = self.lignes_au_hasard(fichier, 1)[0]
            self.toucher(fichier.lignes[numero])
            copie = list(fichier.lignes[numero])
            self.ajouter(fichier, copie, numero + 1)
            self.noter("DOUBLON_EXACT", "doublon", "REJETER", fichier, "ligne de vente exportée deux fois", None, copie)

    def tickets_reexportes(self) -> None:
        """Un ticket ré-exporté avec une autre heure : même code, contenu presque identique."""
        for _repetition in range(self.nombre(10)):
            fichier = self.fichier_au_hasard("ventes", "tickets")
            numero = self.lignes_au_hasard(fichier, 1)[0]
            self.toucher(fichier.lignes[numero])
            copie = list(fichier.lignes[numero])
            heure, minute = (int(morceau) for morceau in copie[fichier.position("heure_vente")].split(":"))
            minute_decalee = min(heure * 60 + minute + int(self.aleatoire.integers(1, 30)), 19 * 60 + 59)
            copie[fichier.position("heure_vente")] = f"{minute_decalee // 60:02d}:{minute_decalee % 60:02d}"
            self.ajouter(fichier, copie)
            self.noter("TICKET_REEXPORTE", "doublon", "REJETER", fichier,
                       "même code ticket, autre heure", None, copie)

    def produits_recrees(self) -> None:
        """Un produit recréé sous un nouveau code, avec le même code EAN."""
        fichier = self.fichier("referentiels/produits.csv")
        # On copie d'abord les lignes : une insertion décale les numéros de ligne.
        originaux = [fichier.lignes[numero] for numero in self.lignes_au_hasard(fichier, self.nombre(5))]
        for rang, original in enumerate(originaux):
            self.toucher(original)
            copie = list(original)
            copie[fichier.position("code_produit")] = f"PARA9{rang + 1:03d}"
            copie[fichier.position("libelle")] = copie[fichier.position("libelle")].upper()
            self.ajouter(fichier, copie)
            self.noter("PRODUIT_RECREE", "doublon", "REJETER", fichier,
                       "nouveau code produit, même EAN, libellé en majuscules", None, copie)

    def referentiels_en_double(self) -> None:
        """Pharmacie ou fournisseur saisi deux fois avec d'autres majuscules ou accents."""
        pharmacies = self.fichier("referentiels/pharmacies.csv")
        originaux = [pharmacies.lignes[numero] for numero in self.lignes_au_hasard(pharmacies, self.nombre(2))]
        for original in originaux:
            self.toucher(original)
            copie = list(original)
            copie[pharmacies.position("code_pharmacie")] = copie[pharmacies.position("code_pharmacie")].lower()
            copie[pharmacies.position("nom_pharmacie")] = sans_accents(copie[pharmacies.position("nom_pharmacie")]).upper()
            self.ajouter(pharmacies, copie)
            self.noter("PHARMACIE_EN_DOUBLE", "doublon", "REJETER", pharmacies,
                       "même pharmacie, code en minuscules, nom sans accents en majuscules", None, copie)
        fournisseurs = self.fichier("referentiels/fournisseurs.csv")
        originaux = [fournisseurs.lignes[numero] for numero in self.lignes_au_hasard(fournisseurs, self.nombre(2))]
        for original in originaux:
            self.toucher(original)
            copie = list(original)
            copie[fournisseurs.position("raison_sociale")] = sans_accents(copie[fournisseurs.position("raison_sociale")]).lower() + " "
            self.ajouter(fournisseurs, copie)
            self.noter("FOURNISSEUR_EN_DOUBLE", "doublon", "REJETER", fournisseurs,
                       "même fournisseur, nom en minuscules sans accents, espace à la fin", None, copie)

    # ------------------------------------------------------------------
    # Erreurs techniques
    # ------------------------------------------------------------------
    def lignes_techniques_fausses(self) -> None:
        """Lignes de vente ajoutées avec un champ vide ou un texte à la place d'un nombre."""
        cas = [("VALEUR_MANQUANTE", "quantite", "", "quantité vide", 10),
               ("VALEUR_MANQUANTE", "prix_unitaire_ttc", "", "prix vide", 10),
               ("TYPE_INVALIDE", "quantite", "deux", "quantité écrite en lettres", 10)]
        for type_erreur, colonne, valeur, description, nombre_de_base in cas:
            for _repetition in range(self.nombre(nombre_de_base)):
                fichier = self.fichier_au_hasard("ventes", "lignes_tickets")
                numero = self.lignes_au_hasard(fichier, 1)[0]
                self.toucher(fichier.lignes[numero])
                copie = list(fichier.lignes[numero])
                copie[fichier.position("numero_ligne")] = "99"
                copie[fichier.position(colonne)] = valeur
                self.ajouter(fichier, copie, numero + 1)
                self.noter(type_erreur, "technique", "REJETER", fichier, description, None, copie)

    def ean_invalides(self) -> None:
        """Produits ajoutés avec un code EAN dont la clé de contrôle est fausse."""
        fichier = self.fichier("referentiels/produits.csv")
        originaux = [fichier.lignes[numero] for numero in self.lignes_au_hasard(fichier, self.nombre(5))]
        for rang, original in enumerate(originaux):
            self.toucher(original)
            copie = list(original)
            ean = copie[fichier.position("code_ean13")]
            cle_fausse = str((int(ean[-1]) + 1 + int(self.aleatoire.integers(8))) % 10)
            copie[fichier.position("code_produit")] = f"PARA8{rang + 1:03d}"
            copie[fichier.position("code_ean13")] = ean[:-1] + cle_fausse
            self.ajouter(fichier, copie)
            self.noter("EAN_INVALIDE", "technique", "REJETER", fichier, "clé de contrôle EAN fausse", None, copie)

    def formats_a_corriger(self) -> None:
        """Valeurs justes mais mal écrites : point décimal, espaces autour d'un code."""
        cas = [("FORMAT_DECIMAL", "prix_unitaire_ttc", lambda valeur: valeur.replace(",", "."), "point au lieu de virgule", 15),
               ("ESPACES_CODE", "code_produit", lambda valeur: f" {valeur} ", "espaces autour du code produit", 15)]
        for type_erreur, colonne, transformation, description, nombre_de_base in cas:
            for _repetition in range(self.nombre(nombre_de_base)):
                fichier = self.fichier_au_hasard("ventes", "lignes_tickets")
                position = fichier.position(colonne)
                # On ne touche qu'une ligne propre, et seulement si la modification change vraiment le texte.
                numeros = self.lignes_au_hasard(fichier, 1, lambda ligne: ligne[position].strip() == ligne[position]
                                                and transformation(ligne[position]) != ligne[position])
                if not numeros:
                    continue
                origine, injectee = self.modifier(fichier, numeros[0], colonne, transformation(fichier.valeur(numeros[0], colonne)))
                self.noter(type_erreur, "bruit_texte", "CORRIGER", fichier, description, origine, injectee)

    def textes_bruites(self) -> None:
        """Catégorie ou marque avec d'autres majuscules, accents ou espaces."""
        fichier = self.fichier("referentiels/produits.csv")
        variantes = [str.lower, str.upper, lambda texte: f"{texte}  ", sans_accents]
        for numero in self.lignes_au_hasard(fichier, self.nombre(25)):
            colonne = "categorie" if self.aleatoire.random() < 0.6 else "marque"
            valeur = fichier.valeur(numero, colonne)
            variante = variantes[int(self.aleatoire.integers(len(variantes)))](valeur)
            if variante == valeur:
                variante = valeur.upper()
            origine, injectee = self.modifier(fichier, numero, colonne, variante)
            self.noter("CASSE_ACCENTS_ESPACES", "bruit_texte", "CORRIGER", fichier,
                       f"{colonne} écrite autrement", origine, injectee)

    # ------------------------------------------------------------------
    # Erreurs métier et de référence
    # ------------------------------------------------------------------
    def ajouter_ticket(self, type_erreur: str, famille: str, action: str, description: str, ticket_modele: list[str],
                       ligne_modele: list[str], tickets: FichierCsv, lignes: FichierCsv, code_ticket: str,
                       date_vente: str, code_produit: str, quantite: int, prix_unitaire: float) -> None:
        """Ajoute un ticket d'une seule ligne (en-tête + ligne), cohérent en interne."""
        montant = nombre_en_texte(quantite * prix_unitaire)
        nouveau_ticket = list(ticket_modele)
        valeurs_ticket = {"code_ticket": code_ticket, "date_vente": date_vente, "nombre_lignes": "1",
                          "nombre_articles": str(quantite), "montant_avant_remise_ttc": montant,
                          "remise_ttc": "0,0", "montant_ttc": montant}
        for colonne, valeur in valeurs_ticket.items():
            nouveau_ticket[tickets.position(colonne)] = valeur
        nouvelle_ligne = list(ligne_modele)
        valeurs_ligne = {"code_ticket": code_ticket, "numero_ligne": "1", "code_produit": code_produit,
                         "quantite": str(quantite), "prix_unitaire_ttc": nombre_en_texte(prix_unitaire),
                         "remise_ttc": "0,0", "montant_ttc": montant, "date_vente": date_vente}
        for colonne, valeur in valeurs_ligne.items():
            nouvelle_ligne[lignes.position(colonne)] = valeur
        self.ajouter(tickets, nouveau_ticket)
        self.ajouter(lignes, nouvelle_ligne)
        self.noter(type_erreur, famille, action, tickets, description, None, nouveau_ticket)
        self.noter(type_erreur, famille, action, lignes, description, None, nouvelle_ligne)

    def tickets_speciaux(self) -> None:
        """Retours clients, dates futures, produits inconnus et produits offerts (piège)."""
        derniere_date = max(chemin.stem[-7:] for chemin in (self.dossier / "ventes").glob("tickets_*.csv"))
        cas = [("RETOUR_CLIENT", "metier", "ISOLER", "retour client : quantité et montant négatifs", 10),
               ("DATE_FUTURE", "metier", "REJETER", "date de vente dans le futur", 5),
               ("PRODUIT_INCONNU", "reference", "REJETER", "produit absent du catalogue", 5),
               ("PRODUIT_OFFERT", "piege", "GARDER", "produit offert à 0 € : correct", 10)]
        for type_erreur, famille, action, description, nombre_de_base in cas:
            for rang in range(self.nombre(nombre_de_base)):
                # Pour une date future, on écrit dans le dernier mois exporté.
                mois = derniere_date if type_erreur == "DATE_FUTURE" else None
                lignes = (self.fichier(f"ventes/lignes_tickets_{mois}.csv") if mois
                          else self.fichier_au_hasard("ventes", "lignes_tickets"))
                tickets = self.fichier(lignes.chemin_relatif.replace("lignes_tickets", "tickets"))
                numero = self.lignes_au_hasard(lignes, 1)[0]
                ligne_modele = lignes.lignes[numero]
                code_origine = ligne_modele[lignes.position("code_ticket")]
                ticket_modele = next(ligne for ligne in tickets.lignes if ligne[tickets.position("code_ticket")] == code_origine)
                code_pharmacie, date_compacte = code_origine.split("-")[:2]
                date_vente = ligne_modele[lignes.position("date_vente")]
                code_produit = ligne_modele[lignes.position("code_produit")].strip()
                prix = texte_en_nombre(ligne_modele[lignes.position("prix_unitaire_ttc")] or "0")
                quantite = 1
                if type_erreur == "RETOUR_CLIENT":
                    code_ticket, quantite = f"{code_origine}-R", -1
                elif type_erreur == "DATE_FUTURE":
                    date_future = dt.date.fromisoformat(date_vente) + dt.timedelta(days=365 + int(self.aleatoire.integers(300)))
                    date_vente = date_future.isoformat()
                    code_ticket = f"{code_pharmacie}-{date_future:%Y%m%d}-{8000 + rang:04d}"
                elif type_erreur == "PRODUIT_INCONNU":
                    code_ticket, code_produit = f"{code_pharmacie}-{date_compacte}-{8500 + rang:04d}", f"PARA7{rang + 1:03d}"
                else:
                    code_ticket, prix = f"{code_pharmacie}-{date_compacte}-{9000 + rang:04d}", 0.0
                self.ajouter_ticket(type_erreur, famille, action, description, ticket_modele, ligne_modele, tickets, lignes,
                                    code_ticket, date_vente, code_produit, quantite, prix)

    def valeurs_metier_fausses(self) -> None:
        """Surlivraison et stock négatif : des valeurs impossibles."""
        for _repetition in range(self.nombre(5)):
            fichier = self.fichier_au_hasard("achats", "lignes_reception")
            position = fichier.position("quantite_recue")
            numeros = self.lignes_au_hasard(fichier, 1, lambda ligne: ligne[position] not in ("", "0"))
            if not numeros:
                continue
            quantite = int(fichier.valeur(numeros[0], "quantite_recue"))
            origine, injectee = self.modifier(fichier, numeros[0], "quantite_recue", str(quantite * 3 + 2))
            self.noter("SURLIVRAISON", "metier", "REJETER", fichier, "quantité reçue supérieure à la commande", origine, injectee)
        for _repetition in range(self.nombre(5)):
            fichier = self.fichier_au_hasard("stock", "inventaires")
            numero = self.lignes_au_hasard(fichier, 1)[0]
            origine, injectee = self.modifier(fichier, numero, "quantite_en_stock", str(-int(self.aleatoire.integers(1, 6))))
            self.noter("STOCK_NEGATIF", "metier", "REJETER", fichier, "stock négatif à l'inventaire", origine, injectee)


def injecter_erreurs(dossier: Path, multiplicateur: float = 1.0, graine: int = 42) -> pd.DataFrame:
    """Abîme le jeu construit dans dossier et renvoie le journal des erreurs."""
    if not 0 < multiplicateur <= 20:
        raise ValueError("le multiplicateur d'erreurs doit être entre 0 et 20")
    dossier = Path(dossier)
    if (dossier / "_verite_terrain" / FICHIER_JOURNAL).exists():
        raise ValueError("ce jeu contient déjà des erreurs injectées : reconstruis-le d'abord")
    injecteur = Injecteur(dossier, np.random.default_rng(graine + 1000), multiplicateur)
    injecteur.doublons_exacts()
    injecteur.tickets_reexportes()
    injecteur.produits_recrees()
    injecteur.referentiels_en_double()
    injecteur.lignes_techniques_fausses()
    injecteur.ean_invalides()
    injecteur.formats_a_corriger()
    injecteur.textes_bruites()
    injecteur.tickets_speciaux()
    injecteur.valeurs_metier_fausses()
    return injecteur.enregistrer_tout()
