// Pages « Risque de rupture » et « Tuile produits à risque » : risque_rupture.py et generer_tuile.py de la V2,
// calculés en phase 2 (simulation de Monte-Carlo).

import { lire } from './api.js';
import { element } from './elements.js';
import {
  carte, choix, choixPharmacie, COULEURS_RISQUE, indicateurs, jourLong, listePharmacies, nombre, pageAvecChoix, pastille,
  tableauV2, texteRiche,
} from './v2_outils.js';

const HORIZONS = [15, 30, 60];
const reglages = { horizon: 15, niveau: '', nombre: 50, tuile: 5 };
const pourcent = (probabilite) => `${Math.floor(probabilite * 100)} %`;          // tronqué, comme la V2 : 99,5 % -> 99 %
const majuscule = (texte) => texte.charAt(0).toUpperCase() + texte.slice(1);

function listeDeChoix(libelle, valeurs, cle, recharger) {
  const liste = element('select', { attributs: { 'aria-label': libelle } }, valeurs.map(([valeur, texte]) =>
    element('option', { texte, attributs: { value: valeur } })));
  liste.value = String(reglages[cle]);
  liste.addEventListener('change', () => {
    reglages[cle] = typeof reglages[cle] === 'number' ? Number(liste.value) : liste.value;
    recharger();
  });
  return element('label', { texte: `${libelle} ` }, [liste]);
}

function choixHorizon(recharger) {
  return listeDeChoix('Horizon', HORIZONS.map((horizon) => [horizon, `${horizon} jours`]), 'horizon', recharger);
}

// ---------------------------------------------------------------------------
// Tuile « Couverture produits à risque » (design de la tuile de la V2)
// ---------------------------------------------------------------------------
function tuile(risques, nombreLignes) {
  const compteurs = risques.compteurs; const horizon = risques.horizon;
  const lignes = risques.produits.slice(0, nombreLignes).map((produit) => {
    const probabilite = produit[`probaRupture${horizon}Jours`];
    const couleur = COULEURS_RISQUE[produit.risque];
    const valeur = element('span', { classe: 'v2-tuile-valeur' }, [
      produit.couvertureJours == null || produit.couvertureJours < 1 ? '0' : nombre(produit.couvertureJours, 0), element('small', { texte: ' j' })]);
    valeur.style.setProperty('color', couleur);
    return element('li', { classe: 'v2-tuile-ligne', titre: `Stock ${produit.stockActuel} · en-cours ${produit.enCoursFournisseur} · `
      + `risque ${pourcent(probabilite)} à ${horizon} j` }, [
      pastille(couleur, 'v2-tuile-point'),
      element('span', { classe: 'v2-tuile-libelle' }, [produit.libelle, element('small', { texte: `${produit.codeProduit} · ${pourcent(probabilite)}` })]),
      valeur,
    ]);
  });
  return element('div', { classe: 'v2-tuile' }, [
    element('h3', { texte: `Couverture produits à risque — ${risques.codePharmacie}` }),
    element('div', { classe: 'sous-titre', texte: `Jours de stock restants · risque à ${horizon} j · calcul du ${jourLong(compteurs.dateCalcul)} · `
      + `${compteurs[`ruptureProbable${horizon}Jours`]} probable(s), ${compteurs[`aSurveiller${horizon}Jours`]} à surveiller · `
      + `${compteurs.rupturesActuelles} déjà en rupture (non affichés)` }),
    element('ul', {}, lignes.length ? lignes : [element('li', { classe: 'v2-tuile-ligne', texte: 'Aucune donnée' })]),
    element('div', { classe: 'v2-tuile-legende' }, Object.entries(COULEURS_RISQUE).map(([niveau, couleur]) =>
      element('span', {}, [pastille(couleur, ''), niveau]))),
  ]);
}

// ---------------------------------------------------------------------------
// Page « Risque de rupture »
// ---------------------------------------------------------------------------
function blocCompteurs(risques) {
  const compteurs = risques.compteurs;
  return indicateurs([
    { libelle: 'Déjà en rupture', valeur: [nombre(compteurs.rupturesActuelles)], detail: ['stock à 0 la dernière semaine : non simulés'] },
    ...HORIZONS.map((horizon) => ({ libelle: `Rupture probable à ${horizon} jours`,
      valeur: [{ texte: nombre(compteurs[`ruptureProbable${horizon}Jours`]), classe: 'negatif' }],
      detail: [`${compteurs[`aSurveiller${horizon}Jours`]} à surveiller (20 à 50 %)`] })),
    { libelle: 'Produits simulés', valeur: [nombre(compteurs.produitsSimules)], detail: [`calcul du ${jourLong(compteurs.dateCalcul)}`] },
  ]);
}

function tableauRisques(risques) {
  const colonnesProbas = HORIZONS.map((horizon) => ({ titre: `${horizon} j`, nombre: true,
    valeur: (produit) => (horizon === risques.horizon ? [{ gras: pourcent(produit[`probaRupture${horizon}Jours`]) }]
      : pourcent(produit[`probaRupture${horizon}Jours`])) }));
  return carte([
    element('h3', { texte: `Produits les plus à risque à ${risques.horizon} jours` }),
    element('div', { classe: 'sous-titre', texte: 'Probabilité de rupture en continuant la politique de commande habituelle ; '
      + '« sans commande » : si plus aucune commande n’est passée.' }),
    tableauV2([
      { titre: 'Risque', valeur: (produit) => [pastille(COULEURS_RISQUE[produit.risque]), produit.risque] },
      { titre: 'Produit', valeur: (produit) => [{ gras: produit.codeProduit }, ` ${produit.libelle}`, { retour: true },
        { texte: `${produit.categorie} · ${produit.marque} · ${produit.codeFournisseur}`, classe: 'sous-titre' }] },
      { titre: 'Stock', nombre: true, valeur: (produit) => nombre(produit.stockActuel) },
      { titre: 'En-cours', nombre: true, valeur: (produit) => nombre(produit.enCoursFournisseur) },
      { titre: 'Demande / jour', nombre: true, valeur: (produit) => nombre(produit.demandeMoyenneJour, 2) },
      { titre: 'Couverture', nombre: true, valeur: (produit) => `${nombre(produit.couvertureJours, 1)} j` },
      ...colonnesProbas,
      { titre: `Sans commande ${risques.horizon} j`, nombre: true, valeur: (produit) => pourcent(produit[`probaSansCommande${risques.horizon}Jours`]) },
      { titre: '1re rupture', nombre: true, valeur: (produit) => (produit.jourRuptureMedian == null ? '—' : `j+${produit.jourRuptureMedian}`) },
    ], risques.produits, 'Aucun produit à ce niveau de risque.'),
  ]);
}

function methode() {
  return carte([element('h3', { texte: 'Méthode' }), element('ul', { classe: 'v2-attention' }, [
    ['Demande prévue : ', { gras: 'niveau des 8 dernières semaines × saisonnalité de la catégorie' }, ', avec l’incertitude mesurée sur les semaines passées.'],
    ['Approvisionnement : commandes en cours et futures commandes selon la ', { gras: 'règle habituelle du produit' },
      ' (en semaines de couverture), avec les retards et les non-livraisons observés chez le fournisseur.'],
    [{ gras: '1 000 scénarios' }, ' simulés jour par jour : la probabilité est la part des scénarios où le stock tombe à 0.'],
    ['Seuils : ', { gras: 'probable' }, ' à partir de 50 %, ', { gras: 'à surveiller' }, ' de 20 à 50 %.'],
  ].map((morceaux) => element('li', {}, texteRiche(morceaux))))]);
}

export async function pageRisques(zone) {
  const pharmacies = await listePharmacies();
  const niveaux = [['', 'tous'], ...Object.keys(COULEURS_RISQUE).map((niveau) => [niveau, majuscule(niveau)])];
  await pageAvecChoix(zone, (recharger) => carte([element('div', { classe: 'v2-choix' }, [
    choixPharmacie(pharmacies, recharger), choixHorizon(recharger), listeDeChoix('Niveau', niveaux, 'niveau', recharger),
    listeDeChoix('Produits affichés', [[20, '20'], [50, '50'], [200, '200'], [500, '500']], 'nombre', recharger),
  ])]), async () => {
    const risques = await lire('/analyses-v2/risques-rupture', { pharmacie: choix.pharmacie, horizon: reglages.horizon,
      niveau: reglages.niveau, nombre: reglages.nombre });
    return [blocCompteurs(risques), tableauRisques(risques), methode()];
  });
}

export async function pageTuile(zone) {
  const pharmacies = await listePharmacies();
  await pageAvecChoix(zone, (recharger) => carte([element('div', { classe: 'v2-choix' }, [
    choixPharmacie(pharmacies, recharger), choixHorizon(recharger),
    listeDeChoix('Lignes', [[5, '5'], [8, '8'], [10, '10']], 'tuile', recharger),
  ])]), async () => {
    const risques = await lire('/analyses-v2/risques-rupture', { pharmacie: choix.pharmacie, horizon: reglages.horizon, nombre: reglages.tuile });
    return [tuile(risques, reglages.tuile),
      element('p', { classe: 'v2-note', texte: 'Tuile de la page d’accueil : les produits les plus à risque, avec leurs jours de stock restants.' })];
  });
}
