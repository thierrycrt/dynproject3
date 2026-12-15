// Les pages. Chaque page reçoit la zone où s'afficher et les filtres choisis, puis lit l'API.

import { lire } from './api.js';
import { carte, element, tableau, voirLesDonnees } from './elements.js';
import { barresHorizontales, couleurIndice, courbeMensuelle } from './graphiques.js';
import {
  decimal, euros, eurosCentimes, millionsEuros, multiplicateur, nombre, pourcentage,
} from './format.js';

const NOMS_MOIS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.'];
const NOMS_EXPOSITIONS = {
  TETE_DE_GONDOLE: 'Tête de gondole',
  VITRINE_SEULE: 'Vitrine seule',
  VITRINE_ET_TETE_DE_GONDOLE: 'Vitrine + tête de gondole',
};

// ---------------------------------------------------------------------------
export async function pageVueEnsemble(zone, filtres) {
  // Les quatre appels partent en même temps.
  const [indicateurs, mensuelles, categories, pharmacies] = await Promise.all([
    lire('/ventes/indicateurs', filtres), lire('/ventes/mensuelles', filtres),
    lire('/ventes/categories', filtres), lire('/ventes/pharmacies', filtres)]);
  zone.append(
    element('div', { classe: 'cartes' }, [
      carte("Chiffre d'affaires TTC", millionsEuros(indicateurs.chiffreAffairesTtc), euros(indicateurs.chiffreAffairesTtc)),
      carte('Marge estimée HT', millionsEuros(indicateurs.margeEstimeeHt), euros(indicateurs.margeEstimeeHt)),
      carte('Taux de marge', pourcentage(indicateurs.tauxDeMarge)),
      carte('Tickets', nombre(indicateurs.nombreTickets)),
      carte('Panier moyen TTC', eurosCentimes(indicateurs.panierMoyenTtc)),
    ]),
    element('h2', { texte: "Chiffre d'affaires par mois" }),
    courbeMensuelle(mensuelles.map((ligne) => ({ mois: ligne.mois, valeur: ligne.chiffreAffairesTtc })), euros,
      "Chiffre d'affaires TTC par mois"),
    voirLesDonnees([
      { titre: 'Mois', valeur: (ligne) => ligne.mois },
      { titre: 'CA TTC', valeur: (ligne) => euros(ligne.chiffreAffairesTtc) },
      { titre: 'Marge HT', valeur: (ligne) => euros(ligne.margeEstimeeHt) },
    ], mensuelles),
    element('div', { classe: 'deux-colonnes' }, [
      element('section', {}, [
        element('h2', { texte: 'Par catégorie' }),
        barresHorizontales(categories.map((ligne) => ({
          libelle: ligne.categorie, valeur: ligne.chiffreAffairesTtc,
          detail: `marge ${decimal(ligne.tauxDeMargePourcent)} %` })), euros),
      ]),
      element('section', {}, [
        element('h2', { texte: 'Par pharmacie' }),
        barresHorizontales(pharmacies.map((ligne) => ({
          libelle: ligne.pharmacie, valeur: ligne.chiffreAffairesTtc,
          detail: `panier moyen ${eurosCentimes(ligne.panierMoyenTtc)}, ${decimal(ligne.ticketsParJour)} tickets par jour`,
        })), euros),
      ]),
    ]),
  );
}

// ---------------------------------------------------------------------------
const TAILLE_PAGE = 25;
const choixProduits = { pharmacie: 'PH0001', classe: '', page: 1 };

export async function pageProduits(zone) {
  const pharmacies = await lire('/pharmacies');
  const listePharmacies = element('select', {}, pharmacies.map((pharmacie) =>
    element('option', { texte: `${pharmacie.codePharmacie} — ${pharmacie.ville}`,
                        attributs: { value: pharmacie.codePharmacie } })));
  listePharmacies.value = choixProduits.pharmacie;
  const listeClasses = element('select', {}, [['', 'toutes'], ['A', 'A'], ['B', 'B'], ['C', 'C']].map(([valeur, texte]) =>
    element('option', { texte, attributs: { value: valeur } })));
  listeClasses.value = choixProduits.classe;
  const resultats = element('div');

  async function afficher() {
    resultats.replaceChildren(element('p', { classe: 'chargement', texte: 'Chargement…' }));
    // encodeURIComponent : le code est placé dans l'adresse, on le protège.
    const page = await lire(`/produits/abc/${encodeURIComponent(choixProduits.pharmacie)}`, {
      page: choixProduits.page, taillePage: TAILLE_PAGE, classe: choixProduits.classe });
    const nombreDePages = Math.max(1, Math.ceil(page.total / TAILLE_PAGE));
    const precedente = element('button', { texte: 'Précédente', attributs: { type: 'button' } });
    const suivante = element('button', { texte: 'Suivante', attributs: { type: 'button' } });
    precedente.disabled = choixProduits.page <= 1;
    suivante.disabled = choixProduits.page >= nombreDePages;
    precedente.addEventListener('click', () => { choixProduits.page -= 1; afficher(); });
    suivante.addEventListener('click', () => { choixProduits.page += 1; afficher(); });
    resultats.replaceChildren(
      tableau([
        { titre: 'Rang', valeur: (produit) => produit.rang },
        { titre: 'Produit', valeur: (produit) => produit.libelle },
        { titre: 'Catégorie', valeur: (produit) => produit.categorie },
        { titre: 'Classe', valeur: (produit) => produit.classeAbc },
        { titre: 'Quantité 12 mois', valeur: (produit) => nombre(produit.quantiteVendue12Mois) },
        { titre: 'CA HT 12 mois', valeur: (produit) => euros(produit.chiffreAffairesHt12Mois) },
      ], page.elements),
      element('div', { classe: 'pagination' }, [precedente,
        element('span', { texte: `Page ${choixProduits.page} sur ${nombreDePages} (${nombre(page.total)} produits)` }),
        suivante]),
    );
  }

  listePharmacies.addEventListener('change', () => {
    choixProduits.pharmacie = listePharmacies.value; choixProduits.page = 1; afficher(); });
  listeClasses.addEventListener('change', () => {
    choixProduits.classe = listeClasses.value; choixProduits.page = 1; afficher(); });
  zone.append(
    element('p', { texte: "Sur les 12 derniers mois : les produits A font 80 % du chiffre d'affaires, "
                          + 'les B les 15 % suivants, les C les 5 % restants.' }),
    element('div', { classe: 'choix' }, [
      element('label', { texte: 'Pharmacie ' }, [listePharmacies]),
      element('label', { texte: 'Classe ' }, [listeClasses]),
    ]),
    resultats,
  );
  await afficher();
}

// ---------------------------------------------------------------------------
export async function pageSaisonnalite(zone) {
  const indices = await lire('/saisonnalite');
  const parCategorie = new Map();
  for (const indice of indices) {
    const ligne = parCategorie.get(indice.categorie) ?? new Array(12).fill(1);
    ligne[indice.numeroMois - 1] = indice.indiceSaisonnier;
    parCategorie.set(indice.categorie, ligne);
  }
  const entete = element('tr', {}, [element('th', { texte: 'Catégorie' }),
    ...NOMS_MOIS.map((mois) => element('th', { texte: mois }))]);
  const lignes = [...parCategorie.entries()].map(([categorie, valeurs]) => element('tr', {}, [
    element('th', { texte: categorie, attributs: { scope: 'row' } }),
    ...valeurs.map((indice, rang) => {
      const caseIndice = element('td', { texte: decimal(indice, 1),
                                        titre: `${categorie}, ${NOMS_MOIS[rang]} : ${decimal(indice, 2)}` });
      caseIndice.style.background = couleurIndice(indice);
      if (indice > 1.6 || indice < 0.4) caseIndice.classList.add('fonce');
      return caseIndice;
    }),
  ]));
  zone.append(
    element('p', { texte: 'Indice 1 = mois moyen ; 2 = mois deux fois plus fort ; 0,5 = deux fois plus faible. '
                          + 'Rouge = au-dessus de la moyenne, bleu = en dessous. Toutes pharmacies réelles confondues.' }),
    element('table', { classe: 'carte-chaleur' }, [element('thead', {}, [entete]), element('tbody', {}, lignes)]),
  );
}

// ---------------------------------------------------------------------------
export async function pageMisesEnAvant(zone) {
  const effet = await lire('/mises-en-avant/effet');
  zone.append(
    element('p', { texte: "Les tickets ne disent pas si un produit était mis en avant. L'effet est estimé : ventes "
      + "pendant la mise en avant, comparées à celles d'avant, corrigées par l'évolution du même produit dans les "
      + 'pharmacies qui ne le mettent pas en avant. Effet ×1,8 = +80 % de ventes.' }),
    element('div', { classe: 'cartes' }, effet.parExposition.map((exposition) =>
      carte(NOMS_EXPOSITIONS[exposition.exposition] ?? exposition.exposition, multiplicateur(exposition.effetMoyen),
        `${nombre(exposition.nombreDiffusions)} diffusions, ${nombre(exposition.ventesSupplementaires)} unités vendues en plus`))),
    element('h2', { texte: 'Hausse des ventes en tête de gondole, par catégorie' }),
    // Effet ×1,8 -> barre de +80 % : les barres partent de zéro.
    barresHorizontales(effet.tetesDeGondoleParCategorie.map((ligne) => ({
      libelle: ligne.categorie, valeur: ((ligne.effetMoyen ?? 1) - 1) * 100,
      detail: `${multiplicateur(ligne.effetMoyen)}, ${nombre(ligne.nombreDiffusions)} diffusions` })),
    (valeur) => `+${Math.round(valeur)} %`),
  );
}

// ---------------------------------------------------------------------------
export async function pageAchatsStock(zone, filtres) {
  const [gratuites, fournisseurs, stock] = await Promise.all([
    lire('/achats/unites-gratuites'), lire('/achats/fournisseurs'), lire('/stock/mensuel', filtres)]);
  const annees = [...new Set(gratuites.map((ligne) => ligne.annee))].sort((premiere, seconde) => seconde - premiere);
  const listeAnnees = element('select', {}, annees.map((annee) =>
    element('option', { texte: annee, attributs: { value: annee } })));
  const zoneAnnee = element('div');

  function afficherAnnee() {
    const lignes = gratuites.filter((ligne) => ligne.annee === Number(listeAnnees.value));
    const total = lignes.reduce((somme, ligne) => somme + ligne.valeurUnitesGratuitesHt, 0);
    zoneAnnee.replaceChildren(
      element('p', { texte: `Valeur totale : ${euros(total)} HT` }),
      barresHorizontales(lignes.map((ligne) => ({
        libelle: ligne.fournisseur, valeur: ligne.valeurUnitesGratuitesHt,
        detail: `${nombre(ligne.unitesGratuitesRecues)} unités, ${decimal(ligne.tauxGratuitePourcent)} % de gratuité`,
      })), euros));
  }

  listeAnnees.addEventListener('change', afficherAnnee);
  zone.append(
    element('h2', { texte: 'Unités gratuites obtenues des laboratoires' }),
    element('label', { texte: 'Année ' }, [listeAnnees]),
    zoneAnnee,
    element('h2', { texte: 'Service des fournisseurs' }),
    tableau([
      { titre: 'Fournisseur', valeur: (ligne) => ligne.fournisseur },
      { titre: 'Lignes reçues', valeur: (ligne) => nombre(ligne.lignesRecues) },
      { titre: 'En rupture', valeur: (ligne) => nombre(ligne.lignesEnRupture) },
      { titre: 'Partielles', valeur: (ligne) => nombre(ligne.lignesPartielles) },
      { titre: 'Taux de service', valeur: (ligne) => `${decimal(ligne.tauxServicePourcent)} %` },
      { titre: 'Délai moyen', valeur: (ligne) => `${decimal(ligne.delaiMoyenJours)} j` },
    ], fournisseurs),
    element('h2', { texte: 'Stock de fin de mois (selon les filtres)' }),
    element('h3', { texte: 'Valeur du stock HT' }),
    courbeMensuelle(stock.map((ligne) => ({ mois: ligne.mois, valeur: ligne.valeurStockHt })), euros,
      'Valeur du stock HT par mois'),
    element('h3', { texte: 'Couverture (jours de vente que le stock permet de tenir)' }),
    courbeMensuelle(stock.map((ligne) => ({ mois: ligne.mois, valeur: ligne.couvertureJoursMoyenne ?? 0 })), nombre,
      'Couverture du stock en jours'),
  );
  afficherAnnee();
}

// ---------------------------------------------------------------------------
export async function pageQualite(zone) {
  const [etat, qualite, executions] = await Promise.all([lire('/etat'), lire('/qualite'), lire('/executions')]);
  const somme = (choisir) => qualite.parTable.reduce((total, table) => total + choisir(table), 0);
  zone.append(
    element('h2', { texte: 'État des phases' }),
    tableau([
      { titre: 'Phase', valeur: (phase) => phase.phase },
      { titre: 'Nom', valeur: (phase) => phase.nom },
      { titre: 'Résultat', valeur: (phase) => (phase.disponible ? '✓ disponible' : '✗ absent') },
      { titre: 'Date', valeur: (phase) => (phase.dateResultat ? phase.dateResultat.slice(0, 16).replace('T', ' ') : '—') },
    ], etat),
    element('h2', { texte: 'Contrôles de la phase 1' }),
    element('div', { classe: 'cartes' }, [
      carte('Lignes lues', nombre(somme((table) => table.lignesLues))),
      carte('En quarantaine', nombre(somme((table) => table.lignesRejetees))),
      carte('Isolées (retours)', nombre(somme((table) => table.lignesIsolees))),
      carte('Valeurs corrigées', nombre(somme((table) => table.valeursCorrigees))),
    ]),
    tableau([
      { titre: 'Table', valeur: (regle) => regle.table },
      { titre: 'Statut', valeur: (regle) => regle.statut },
      { titre: 'Règle', valeur: (regle) => regle.regle },
      { titre: 'Lignes', valeur: (regle) => nombre(regle.nombreLignes) },
      { titre: 'Explication', valeur: (regle) => regle.explication ?? '' },
    ], qualite.parRegle),
    element('h2', { texte: 'Dernières exécutions lancées par l’API' }),
    tableau([
      { titre: 'Identifiant', valeur: (execution) => execution.identifiant },
      { titre: 'Action', valeur: (execution) => execution.action },
      { titre: 'Par', valeur: (execution) => execution.utilisateur },
      { titre: 'Statut', valeur: (execution) => execution.statut + (execution.messageErreur ? ` (${execution.messageErreur})` : '') },
      { titre: 'Début', valeur: (execution) => execution.debut.slice(0, 16).replace('T', ' ') },
      { titre: 'Durée', valeur: (execution) => `${execution.dureeSecondes ?? '—'} s` },
    ], executions),
  );
}
