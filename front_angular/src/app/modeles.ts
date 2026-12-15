// Formes des réponses JSON de l'API (champs en camelCase).
// Elles suivent api/schemas.py : si l'API change, ces interfaces changent aussi.

export interface Probleme {
  type: string;
  title: string;
  status: number;
  detail: string;
}

export interface Page<Element> {
  elements: Element[];
  page: number;
  taillePage: number;
  total: number;
}

export interface EtatPhase {
  phase: number;
  nom: string;
  disponible: boolean;
  dateResultat: string | null;
}

export interface Pharmacie {
  codePharmacie: string;
  nomPharmacie: string;
  ville: string;
  taille: string;
  estPharmacieTest: boolean;
}

export interface Indicateurs {
  chiffreAffairesTtc: number | null;
  chiffreAffairesHt: number | null;
  margeEstimeeHt: number | null;
  tauxDeMarge: number | null;
  quantiteVendue: number | null;
  nombreTickets: number;
  panierMoyenTtc: number | null;
}

export interface VenteMensuelle {
  mois: string;
  chiffreAffairesTtc: number;
  margeEstimeeHt: number;
}

export interface VenteCategorie {
  categorie: string;
  chiffreAffairesTtc: number;
  tauxDeMargePourcent: number | null;
}

export interface VentePharmacie {
  codePharmacie: string;
  pharmacie: string;
  taille: string;
  chiffreAffairesTtc: number;
  nombreTickets: number;
  panierMoyenTtc: number;
  ticketsParJour: number;
}

export interface ProduitAbc {
  rang: number;
  codeProduit: string;
  libelle: string;
  categorie: string;
  classeAbc: string;
  quantiteVendue12Mois: number;
  chiffreAffairesHt12Mois: number;
}

export interface IndiceSaisonnier {
  categorie: string;
  numeroMois: number;
  indiceSaisonnier: number;
}

export interface EffetExposition {
  exposition: string;
  nombreDiffusions: number;
  ventesPendant: number;
  ventesAttenduesSansMiseEnAvant: number;
  ventesSupplementaires: number;
  effetMoyen: number | null;
}

export interface EffetCategorie {
  categorie: string;
  nombreDiffusions: number;
  ventesSupplementaires: number;
  effetMoyen: number | null;
}

export interface EffetMisesEnAvant {
  parExposition: EffetExposition[];
  tetesDeGondoleParCategorie: EffetCategorie[];
}

export interface UnitesGratuites {
  fournisseur: string;
  annee: number;
  unitesGratuitesRecues: number;
  tauxGratuitePourcent: number | null;
  valeurUnitesGratuitesHt: number;
}

export interface ServiceFournisseur {
  fournisseur: string;
  lignesRecues: number;
  lignesEnRupture: number;
  lignesPartielles: number;
  tauxServicePourcent: number;
  delaiMoyenJours: number | null;
}

export interface StockMensuel {
  mois: string;
  valeurStockHt: number;
  couvertureJoursMoyenne: number | null;
  demarqueHt: number;
}

export interface QualiteTable {
  table: string;
  lignesLues: number;
  lignesPropres: number;
  lignesIsolees: number;
  lignesRejetees: number;
  valeursCorrigees: number;
  tauxRejetPourcent: number;
}

export interface QualiteRegle {
  table: string;
  statut: string;
  regle: string;
  nombreLignes: number;
  explication: string | null;
}

export interface Qualite {
  parTable: QualiteTable[];
  parRegle: QualiteRegle[];
}

export interface Execution {
  identifiant: string;
  phases: number[];
  action: string;
  utilisateur: string;
  statut: string;
  phaseEnCours: number | null;
  debut: string;
  fin: string | null;
  dureeSecondes: number | null;
  journal: string[];
  messageErreur: string | null;
}
