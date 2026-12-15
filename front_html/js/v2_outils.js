// Outils communs aux pages reprises de la V2 : mise en forme, axes, cartes, choix de la pharmacie et de la période.
//
// Comme partout dans ce front, tout texte est posé avec textContent (jamais de HTML brut).
// Les couleurs venant des données (couleur d'un produit, d'un emplacement) passent par style.setProperty,
// permis par la politique de sécurité de la page (pas de style écrit dans le HTML).

import { lire } from './api.js';
import { element, elementSvg } from './elements.js';

// Choix gardés quand on change de page puis qu'on revient.
export const choix = { pharmacie: 'PH0001', semaines: 52, produit: null, emplacement: null };

// Couleurs catégorielles dans un ordre fixe (palette de la V2, validée pour le daltonisme) ; au-delà : gris.
export const PALETTE = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647'];
export const COULEUR_AUTRES = '#c4c9d2';
export const COULEURS_RISQUE = { probable: '#d9534f', 'à surveiller': '#f0a33a', faible: '#3fb6a8' };

// ---------------------------------------------------------------------------
// Mise en forme
// ---------------------------------------------------------------------------
export const date = (texte) => new Date(`${texte}T00:00:00`);
export const jourLong = (texte) => date(texte).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short', year: 'numeric' });
export const jourCourt = (texte) => date(texte).toLocaleDateString('fr-FR', { day: '2-digit', month: '2-digit', year: '2-digit' });
export const nomDuMoisCourt = (mois) => date(`${mois}-01`).toLocaleDateString('fr-FR', { month: 'short' });
export function nomDuMoisLong(mois) {
  const texte = date(`${mois}-01`).toLocaleDateString('fr-FR', { month: 'long', year: 'numeric' });
  return texte.charAt(0).toUpperCase() + texte.slice(1);
}
export const nombre = (valeur, decimales = 0) => (valeur == null ? '—'
  : Number(valeur).toLocaleString('fr-FR', { minimumFractionDigits: decimales, maximumFractionDigits: decimales }));
export const euros = (valeur) => `${nombre(valeur == null ? null : Math.round(valeur))} €`;
export const ecart = (valeur) => (valeur == null ? '—' : `${valeur >= 0 ? '+' : '−'}${Math.abs(Math.round(valeur))} %`);
export const signe = (valeur, suffixe = '', decimales = 0) => (valeur == null ? '—'
  : `${valeur >= 0 ? '+' : '−'}${nombre(Math.abs(valeur), decimales)}${suffixe}`);
export const classeEcart = (valeur) => (valeur == null ? '' : valeur >= 0 ? 'positif' : 'negatif');
export const pluriel = (nombreElements, mot) => `${nombreElements} ${mot}${nombreElements > 1 ? 's' : ''}`;

/** Pas de graduation « rond » pour un axe qui va jusqu'à maximum (environ 5 graduations). */
export function graduation(maximum, pasPossibles = [1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000]) {
  const pas = pasPossibles.find((pasEssaye) => maximum / pasEssaye <= 5) ?? pasPossibles[pasPossibles.length - 1] * 2;
  return { pas, maximum: Math.ceil(maximum / pas) * pas || pas };
}

/** Texte avec des parties en gras ou colorées : ['texte', { gras: 'texte' }, { texte, classe }, { pastille: couleur }]. */
export function texteRiche(morceaux) {
  return morceaux.filter((morceau) => morceau !== null && morceau !== '').map((morceau) => {
    if (typeof morceau === 'string') return document.createTextNode(morceau);
    if (morceau instanceof Node) return morceau;
    if (morceau.pastille) return pastille(morceau.pastille);
    if (morceau.retour) return element('br');
    return element(morceau.gras ? 'b' : 'span', { texte: morceau.gras ?? morceau.texte, classe: morceau.classe ?? '' });
  });
}

/** Petit carré de couleur (légende, tableau). */
export function pastille(couleur, classe = 'v2-pastille') {
  const carre = element('i', { classe });
  carre.style.setProperty('background', couleur);
  return carre;
}

export function carte(enfants, classe = '') {
  return element('div', { classe: `v2-carte ${classe}` }, enfants);
}

/** Cartes d'indicateurs : [{ libelle, valeur: [morceaux], detail: [morceaux] }]. */
export function indicateurs(cartes) {
  return element('div', { classe: 'v2-kpis' }, cartes.map((uneCarte) => element('div', { classe: 'v2-kpi' }, [
    element('div', { classe: 'v2-kpi-libelle', texte: uneCarte.libelle }),
    element('div', { classe: 'v2-kpi-valeur' }, texteRiche(uneCarte.valeur)),
    element('div', { classe: 'v2-kpi-detail' }, texteRiche(uneCarte.detail ?? [])),
  ])));
}

/** Tableau : colonnes = [{ titre, nombre (aligné à droite), valeur: (ligne) => morceaux ou texte }]. */
export function tableauV2(colonnes, lignes, messageVide = 'Aucune donnée sur la période.') {
  const entete = element('tr', {}, colonnes.map((colonne) =>
    element('th', { texte: colonne.titre, classe: colonne.nombre ? 'nombre' : '' })));
  const corps = lignes.length ? lignes.map((ligne) => element('tr', {}, colonnes.map((colonne) => {
    const contenu = colonne.valeur(ligne);
    return element('td', { classe: `${colonne.nombre ? 'nombre' : ''} ${colonne.classe?.(ligne) ?? ''}` },
      texteRiche(Array.isArray(contenu) ? contenu : [String(contenu)]));
  }))) : [element('tr', {}, [element('td', { texte: messageVide, classe: 'sous-titre', attributs: { colspan: colonnes.length } })])];
  return element('table', { classe: 'v2-tableau' }, [element('thead', {}, [entete]), element('tbody', {}, corps)]);
}

// ---------------------------------------------------------------------------
// Dessin SVG
// ---------------------------------------------------------------------------
export function svg(largeur, hauteur, description) {
  return elementSvg('svg', { viewBox: `0 0 ${largeur} ${hauteur}`, role: 'img', 'aria-label': description });
}

/** Lignes horizontales de la grille et graduations de l'axe vertical. */
export function grilleHorizontale(dessin, axe, y, gauche, droite, format = nombre) {
  for (let valeur = 0; valeur <= axe.maximum; valeur += axe.pas) {
    dessin.append(elementSvg('line', { x1: gauche, x2: droite, y1: y(valeur), y2: y(valeur), class: 'v2-grille' }));
    dessin.append(elementSvg('text', { x: gauche - 8, y: y(valeur) + 4, 'text-anchor': 'end', class: 'v2-axe' }, format(valeur)));
  }
}

/** Étiquette arrondie (pastille blanche avec un texte). */
export function etiquette(dessin, centre, haut, texte, classeTexte = 'v2-etiquette-texte', classeFond = 'v2-etiquette') {
  const largeur = texte.length * 7 + 14;
  dessin.append(elementSvg('rect', { x: centre - largeur / 2, y: haut, width: largeur, height: 19, rx: 9.5, class: classeFond }));
  dessin.append(elementSvg('text', { x: centre, y: haut + 13.5, 'text-anchor': 'middle', class: classeTexte }, texte));
  return largeur;
}

// ---------------------------------------------------------------------------
// Choix de la pharmacie et de la période
// ---------------------------------------------------------------------------
let pharmaciesConnues = null;

/** Les pharmacies réelles et la pharmacie test (lues une seule fois). */
export async function listePharmacies() {
  if (!pharmaciesConnues) pharmaciesConnues = await lire('/pharmacies');
  return pharmaciesConnues;
}

/** Liste de choix de la pharmacie ; changer appelle quandChange(). */
export function choixPharmacie(pharmacies, quandChange) {
  const liste = element('select', { attributs: { 'aria-label': 'Pharmacie' } }, pharmacies.map((pharmacie) =>
    element('option', { texte: `${pharmacie.codePharmacie} — ${pharmacie.ville}${pharmacie.estPharmacieTest ? ' (test)' : ''}`,
      attributs: { value: pharmacie.codePharmacie } })));
  if (!pharmacies.some((pharmacie) => pharmacie.codePharmacie === choix.pharmacie)) {
    choix.pharmacie = pharmacies.find((pharmacie) => !pharmacie.estPharmacieTest)?.codePharmacie ?? pharmacies[0].codePharmacie;
  }
  liste.value = choix.pharmacie;
  liste.addEventListener('change', () => { choix.pharmacie = liste.value; quandChange(); });
  return element('label', { texte: 'Pharmacie ' }, [liste]);
}

/** Liste de choix de la période (13, 26, 52 ou 104 semaines, comme la V2). */
export function choixPeriode(quandChange) {
  const libelles = { 13: '3 derniers mois', 26: '6 derniers mois', 52: '12 derniers mois', 104: '24 derniers mois' };
  const liste = element('select', { attributs: { 'aria-label': 'Période' } }, Object.entries(libelles).map(([semaines, libelle]) =>
    element('option', { texte: `${libelle} (${semaines} semaines)`, attributs: { value: semaines } })));
  liste.value = String(choix.semaines);
  liste.addEventListener('change', () => { choix.semaines = Number(liste.value); quandChange(); });
  return element('label', { texte: 'Période ' }, [liste]);
}

/**
 * Affiche une page en deux temps : la barre de choix en haut, le contenu en dessous, recalculé à chaque changement.
 * construireBarre(recharger) -> élément ; construireContenu() -> liste d'éléments (async).
 * La barre n'est reconstruite que si barreQuiChange est vrai (par exemple : liste d'emplacements d'une autre pharmacie) ;
 * sinon elle reste en place, et un champ de recherche garde la main pendant la frappe.
 */
export async function pageAvecChoix(zone, construireBarre, construireContenu, barreQuiChange = false) {
  const page = element('div', { classe: 'v2' });
  const zoneBarre = element('div');
  const zoneContenu = element('div', { classe: 'v2-pile' });
  const recharger = async () => {
    if (barreQuiChange) zoneBarre.replaceChildren(construireBarre(recharger));
    zoneContenu.replaceChildren(element('p', { classe: 'chargement', texte: 'Chargement…' }));
    try {
      const elements = await construireContenu();
      if (barreQuiChange) zoneBarre.replaceChildren(construireBarre(recharger));
      zoneContenu.replaceChildren(...elements);
    } catch (erreur) {
      zoneContenu.replaceChildren(element('p', { classe: 'erreur', texte: erreur.message }));
    }
  };
  zoneBarre.replaceChildren(construireBarre(recharger));
  page.append(zoneBarre, zoneContenu);
  zone.append(page);
  await recharger();
}
