// Graphiques en SVG et HTML, sans bibliothèque.
//
// Règles : une seule couleur pour une seule série ; barres qui partent de zéro ;
// info-bulle au survol (attribut title) ; graduations « rondes ».

import { element, elementSvg } from './elements.js';
import { nomDuMois } from './format.js';

/** Barres horizontales triées de la plus grande à la plus petite. lignes = [{ libelle, valeur, detail }]. */
export function barresHorizontales(lignes, format) {
  const triees = [...lignes].sort((premiere, seconde) => seconde.valeur - premiere.valeur);
  const maximum = Math.max(0, ...triees.map((ligne) => ligne.valeur));
  return element('div', { classe: 'barres' }, triees.map((ligne) => {
    const barre = element('span', { classe: 'barre' });
    barre.style.width = `${maximum > 0 ? Math.max(0, (ligne.valeur / maximum) * 100) : 0}%`;
    return element('div', {
      classe: 'barre-ligne',
      titre: `${ligne.libelle} : ${format(ligne.valeur)}${ligne.detail ? ` — ${ligne.detail}` : ''}`,
    }, [
      element('span', { classe: 'barre-libelle', texte: ligne.libelle }),
      element('span', { classe: 'barre-piste' }, [barre]),
      element('span', { classe: 'barre-valeur', texte: format(ligne.valeur) }),
    ]);
  }));
}

/** Graduations rondes (0, 250 000, 500 000…) qui couvrent la plus grande valeur, environ 5 pas. */
export function graduationsRondes(plusGrande) {
  const maximum = Math.max(1, plusGrande);
  const pasBrut = maximum / 5;
  const puissanceDeDix = 10 ** Math.floor(Math.log10(pasBrut));
  const pas = [1, 2, 2.5, 5, 10].map((facteur) => facteur * puissanceDeDix).find((pasRond) => pasRond >= pasBrut);
  const nombreDePas = Math.ceil(maximum / pas);
  return Array.from({ length: nombreDePas + 1 }, (_inutile, rang) => rang * pas);
}

/** Courbe d'une valeur par mois. points = [{ mois: 'AAAA-MM', valeur }]. Axe vertical à partir de zéro. */
export function courbeMensuelle(points, format, titre) {
  const largeur = 800;
  const hauteur = 240;
  const margeGauche = 80;
  const margeBas = 30;
  const margeHaut = 10;
  const graduations = graduationsRondes(Math.max(0, ...points.map((point) => point.valeur)));
  const maximum = graduations[graduations.length - 1];
  const y = (valeur) => margeHaut + (hauteur - margeHaut - margeBas) * (1 - valeur / maximum);
  const pas = points.length > 1 ? (largeur - margeGauche - 20) / (points.length - 1) : 0;
  const x = (rang) => margeGauche + 10 + rang * pas;

  const dessin = elementSvg('svg', { viewBox: `0 0 ${largeur} ${hauteur}`, role: 'img', 'aria-label': titre });
  for (const valeur of graduations) {
    dessin.append(elementSvg('line', { class: 'grille', x1: margeGauche, x2: largeur, y1: y(valeur), y2: y(valeur) }));
    dessin.append(elementSvg('text', { class: 'axe', x: margeGauche - 8, y: y(valeur) + 4, 'text-anchor': 'end' },
      format(valeur)));
  }
  dessin.append(elementSvg('polyline', {
    class: 'courbe', points: points.map((point, rang) => `${x(rang)},${y(point.valeur)}`).join(' '),
  }));
  points.forEach((point, rang) => {
    const cercle = elementSvg('circle', { class: 'point', cx: x(rang), cy: y(point.valeur), r: 4 });
    cercle.append(elementSvg('title', {}, `${nomDuMois(point.mois)} : ${format(point.valeur)}`));
    dessin.append(cercle);
    // Un mois sur trois sous l'axe, pour que les étiquettes ne se chevauchent pas.
    if (rang % 3 === 0) {
      dessin.append(elementSvg('text', { class: 'axe', x: x(rang), y: hauteur - 8, 'text-anchor': 'middle' },
        nomDuMois(point.mois)));
    }
  });
  return dessin;
}

/**
 * Couleur d'un indice saisonnier : bleu sous la moyenne, gris à 1 (mois moyen), rouge au-dessus.
 * Échelle divergente bleu ↔ rouge avec un gris neutre au milieu.
 */
export function couleurIndice(indice) {
  const bleu = [27, 100, 190];
  const gris = [239, 239, 239];
  const rouge = [198, 47, 48];
  const vers = indice < 1 ? bleu : rouge;
  const part = Math.min(1, Math.abs(indice - 1));
  const melange = gris.map((composante, rang) => Math.round(composante + (vers[rang] - composante) * part));
  return `rgb(${melange.join(', ')})`;
}
