"""Le contrat de l'API : forme des réponses JSON.

Dans le code Python, les champs s'écrivent en snake_case (chiffre_affaires_ttc).
Dans le JSON, ils s'écrivent en camelCase (chiffreAffairesTtc), comme l'attend le front Angular.
"""
from __future__ import annotations

import datetime as dt
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel

TypeElement = TypeVar("TypeElement")


class ModeleApi(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class Probleme(ModeleApi):
    """Format des erreurs (norme « problem+json »)."""
    type: str
    title: str
    status: int
    detail: str


class Sante(ModeleApi):
    statut: str
    version: str
    cle_obligatoire: bool       # False en mode local sans clé : le front n'affiche pas la connexion


class EtatPhase(ModeleApi):
    phase: int
    nom: str
    disponible: bool
    date_resultat: dt.datetime | None


class Page(ModeleApi, Generic[TypeElement]):
    elements: list[TypeElement]
    page: int
    taille_page: int
    total: int


class Pharmacie(ModeleApi):
    code_pharmacie: str
    nom_pharmacie: str
    ville: str
    taille: str
    est_pharmacie_test: bool


class Produit(ModeleApi):
    code_produit: str
    code_ean13: str
    libelle: str
    marque: str
    categorie: str
    prix_public_conseille_ttc: float


class Indicateurs(ModeleApi):
    chiffre_affaires_ttc: float | None
    chiffre_affaires_ht: float | None
    marge_estimee_ht: float | None
    taux_de_marge: float | None
    quantite_vendue: float | None
    nombre_tickets: int
    panier_moyen_ttc: float | None


class VenteMensuelle(ModeleApi):
    mois: str
    chiffre_affaires_ttc: float
    marge_estimee_ht: float


class VenteCategorie(ModeleApi):
    categorie: str
    chiffre_affaires_ttc: float
    taux_de_marge_pourcent: float | None


class VentePharmacie(ModeleApi):
    code_pharmacie: str
    pharmacie: str
    taille: str
    chiffre_affaires_ttc: float
    nombre_tickets: int
    panier_moyen_ttc: float
    tickets_par_jour: float


class ProduitAbc(ModeleApi):
    rang: int
    code_produit: str
    libelle: str
    categorie: str
    classe_abc: str
    quantite_vendue_12_mois: int
    chiffre_affaires_ht_12_mois: float


class IndiceSaisonnier(ModeleApi):
    categorie: str
    numero_mois: int
    indice_saisonnier: float


class EffetExposition(ModeleApi):
    exposition: str
    nombre_diffusions: int
    ventes_pendant: float
    ventes_attendues_sans_mise_en_avant: float
    ventes_supplementaires: float
    effet_moyen: float | None


class EffetCategorie(ModeleApi):
    categorie: str
    nombre_diffusions: int
    ventes_supplementaires: float
    effet_moyen: float | None


class EffetMisesEnAvant(ModeleApi):
    par_exposition: list[EffetExposition]
    tetes_de_gondole_par_categorie: list[EffetCategorie]


class UnitesGratuites(ModeleApi):
    fournisseur: str
    annee: int
    unites_gratuites_recues: float
    taux_gratuite_pourcent: float | None
    valeur_unites_gratuites_ht: float


class ServiceFournisseur(ModeleApi):
    fournisseur: str
    lignes_recues: int
    lignes_en_rupture: int
    lignes_partielles: int
    taux_service_pourcent: float
    delai_moyen_jours: float | None


class StockMensuel(ModeleApi):
    mois: str
    valeur_stock_ht: float
    couverture_jours_moyenne: float | None
    demarque_ht: float


class QualiteTable(ModeleApi):
    table: str
    lignes_lues: int
    lignes_propres: int
    lignes_isolees: int
    lignes_rejetees: int
    valeurs_corrigees: int
    taux_rejet_pourcent: float


class QualiteRegle(ModeleApi):
    table: str
    statut: str
    regle: str
    nombre_lignes: int
    explication: str | None


class Qualite(ModeleApi):
    par_table: list[QualiteTable]
    par_regle: list[QualiteRegle]


class EvenementAudit(ModeleApi):
    horodatage: str
    utilisateur: str
    action: str
    parametres: dict
    identifiant_execution: str | None
    resultat: str
    adresse: str | None


# ---------------------------------------------------------------------------
# Étape 2 : lancement et suivi des phases
# ---------------------------------------------------------------------------
class ParametresPhase0(ModeleApi):
    """Réglages de la construction des données. Bornes plus serrées qu'en ligne de commande, pour protéger le poste."""
    nombre_pharmacies: int = Field(20, ge=0, le=50)
    nombre_produits: int = Field(2000, ge=50, le=3000)
    nombre_produits_par_pharmacie: int = Field(1500, ge=10, le=3000)
    date_debut: dt.date = dt.date(2024, 12, 1)
    date_fin: dt.date = dt.date(2026, 11, 30)
    graine: int = Field(42, ge=0, le=2**31 - 1)
    avec_pharmacie_test: bool = True
    multiplicateur_erreurs: float | None = Field(None, gt=0, le=20, description="vide = jeu propre")

    @model_validator(mode="after")
    def verifier_coherence(self):
        if self.nombre_produits_par_pharmacie > self.nombre_produits:
            raise ValueError("nombreProduitsParPharmacie doit être inférieur ou égal à nombreProduits")
        if self.date_fin <= self.date_debut:
            raise ValueError("dateFin doit être après dateDebut")
        if (self.date_fin - self.date_debut).days > 366 * 3:
            raise ValueError("par l'API, la période est limitée à 3 ans")
        if self.nombre_pharmacies == 0 and not self.avec_pharmacie_test:
            raise ValueError("il faut au moins une pharmacie")
        return self


class ParametresPhase1(ModeleApi):
    date_extraction: dt.date | None = Field(None, description="vide = aujourd'hui")


class ParametresChaine(ParametresPhase0):
    """Phases 0 à 3 à la suite."""
    date_extraction: dt.date | None = Field(None, description="vide = aujourd'hui")


class Execution(ModeleApi):
    identifiant: str
    phases: list[int]
    action: str
    utilisateur: str
    parametres: dict
    statut: str
    phase_en_cours: int | None
    debut: str
    fin: str | None
    duree_secondes: float | None
    journal: list[str]
    resumes: dict
    message_erreur: str | None
