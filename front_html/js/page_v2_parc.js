// Page « Parc de mises en avant » : la page « Statistiques de ventes sur écrans » de la V2 (moy_ventes_tgs.py).
// Indicateurs du parc, tableau triable par emplacement, CA additionnel mois par mois, méthode et limites.

import { lire } from './api.js';
import { element, elementSvg } from './elements.js';
import {
  carte, choix, choixPeriode, choixPharmacie, COULEUR_AUTRES, euros, graduation, jourCourt, listePharmacies, nombre,
  nomDuMoisCourt, nomDuMoisLong, PALETTE, pageAvecChoix, pastille, signe, svg, texteRiche,
} from './v2_outils.js';

const AUTRES = 'AUTRES';
// Tri du tableau, gardé quand on change de période.
let tri = { cle: 'montantAdditionnel', decroissant: true };

function barreDeChoix(pharmacies, recharger) {
  return carte([element('div', { classe: 'v2-choix' }, [choixPharmacie(pharmacies, recharger), choixPeriode(recharger)])]);
}

/** Couleur de chaque emplacement : fixée par son code (la couleur suit l'emplacement, pas son classement). */
function couleursDesEmplacements(parc) {
  const codes = parc.parEmplacement.map((ligne) => ligne.codeEmplacement).sort();
  return Object.fromEntries(codes.map((code, rang) => [code, PALETTE[rang] ?? COULEUR_AUTRES]));
}

function grandesCartes(parc) {
  const k = parc.indicateurs;
  const fin = new Date(`${parc.fin}T00:00:00`); fin.setDate(fin.getDate() + 6);       // dimanche de la dernière semaine
  const periode = `Période d'exposition du ${jourCourt(parc.debut)} au ${fin.toLocaleDateString('fr-FR', { day: '2-digit', month: '2-digit', year: '2-digit' })}`;
  const partEnHausse = k.nombreProduits ? (k.nombreProduitsEnHausse / k.nombreProduits) * 100 : null;
  const cartes = [
    { titre: 'Évolution du chiffre d’affaires', valeur: [signe(k.evolutionMontantPourcent, ' %', 1)],
      ligne1: `CA avec mise en avant : ${euros(k.montantAvecMiseEnAvant)}`,
      ligne2: `CA de référence : ${euros(k.montantReference)} · Gain : ${signe(k.montantAdditionnel, ' €')}` },
    { titre: 'CA additionnel généré', valeur: [signe(k.montantAdditionnel, ' €')],
      ligne1: `CA total généré : ${euros(k.montantAvecMiseEnAvant)}`,
      ligne2: `CA de référence : ${euros(k.montantReference)} · Évolution : ${signe(k.evolutionMontantPourcent, ' %', 1)}` },
    { titre: 'Évolution des volumes de vente', valeur: [signe(k.evolutionQuantitePourcent, ' %', 1)],
      ligne1: `Volume avec mise en avant : ${nombre(k.quantiteAvecMiseEnAvant)} unités`,
      ligne2: `Volume de référence : ${nombre(k.quantiteReference)} unités · Gain : ${signe(k.quantiteAdditionnelle)} unités` },
    { titre: 'Nombre de références en évolution +', valeur: [`${k.nombreProduitsEnHausse}/${k.nombreProduits}`,
      element('small', { texte: `${nombre(partEnHausse, 1)} %` })],
      ligne1: 'Références produit en évolution', ligne2: 'vendues au-dessus de leur référence sur leurs semaines de mise en avant' },
  ];
  return element('div', { classe: 'v2-grandes-cartes' }, cartes.map((uneCarte) => element('div', {}, [
    element('div', { classe: 'v2-grande-carte-titre', texte: uneCarte.titre }),
    element('div', { classe: 'v2-grande-carte-periode', texte: periode }),
    carte([element('div', { classe: 'v2-grande-valeur' }, texteRiche(uneCarte.valeur)),
      element('div', { classe: 'v2-ligne-1', texte: uneCarte.ligne1 }), element('div', { classe: 'v2-ligne-2', texte: uneCarte.ligne2 })]),
  ])));
}

// ---------------------------------------------------------------------------
// Tableau par emplacement, triable en cliquant sur un titre de colonne
// ---------------------------------------------------------------------------
const COLONNES = [
  { cle: 'libelle', titre: 'Emplacement', nombre: false },
  { cle: 'nombreDiffusions', titre: 'Campagnes', nombre: true },
  { cle: 'gainMoyenPourcent', titre: 'Gain moyen', nombre: true },
  { cle: 'montantAdditionnel', titre: 'CA additionnel', nombre: true },
  { cle: 'rentabilite', titre: 'Rentabilité', nombre: true },
];

function tableauEmplacements(parc, couleurs) {
  const zone = element('div');
  const dessiner = () => {
    const entete = element('tr', {}, COLONNES.map((colonne) => {
      const titre = element('th', { classe: `triable ${colonne.nombre ? 'nombre' : ''} ${tri.cle === colonne.cle ? 'actif' : ''}`,
        texte: colonne.titre + (tri.cle === colonne.cle ? (tri.decroissant ? ' ↓' : ' ↑') : '') });
      titre.addEventListener('click', () => {
        tri = { cle: colonne.cle, decroissant: tri.cle === colonne.cle ? !tri.decroissant : colonne.cle !== 'libelle' };
        dessiner();
      });
      return titre;
    }));
    const lignes = [...parc.parEmplacement].sort((premiere, seconde) => {
      const valeurA = premiere[tri.cle] ?? -Infinity; const valeurB = seconde[tri.cle] ?? -Infinity;
      const ordre = typeof valeurA === 'string' ? valeurA.localeCompare(valeurB, 'fr') : valeurA - valeurB;
      return tri.decroissant ? -ordre : ordre;
    });
    const gainMaximum = Math.max(1, ...parc.parEmplacement.map((ligne) => ligne.gainMoyenPourcent ?? 0));
    const corps = lignes.map((ligne) => {
      const piste = element('i');
      piste.style.setProperty('width', `${ligne.gainMoyenPourcent == null ? 0 : (Math.max(0, ligne.gainMoyenPourcent) / gainMaximum) * 100}%`);
      const rentabilite = ligne.rentabilite == null ? '—' : element('span', {
        classe: `v2-badge ${ligne.rentabilite >= 1 ? 'v2-badge-ok' : 'v2-badge-ko'}`, texte: `× ${nombre(ligne.rentabilite, 1)}` });
      return element('tr', { titre: `${ligne.nombreProduits} produits · ${ligne.nombreSemainesProduit} semaines-produit · `
        + `occupation ${ligne.tauxOccupationPourcent} % · CA des semaines mises en avant ${euros(ligne.montantTtc)}` }, [
        element('td', {}, [element('b', {}, [pastille(couleurs[ligne.codeEmplacement]), ligne.codeEmplacement]),
          element('div', { classe: 'sous-titre', texte: `${ligne.libelle} · ${ligne.typeEmplacement}` })]),
        element('td', { classe: 'nombre', texte: ligne.nombreDiffusions }),
        element('td', { classe: 'nombre' }, [element('div', { classe: 'v2-gain' }, [element('div', { classe: 'v2-piste' }, [piste]),
          element('b', { texte: signe(ligne.gainMoyenPourcent, ' %') })])]),
        element('td', { classe: 'nombre' }, [element('b', { texte: signe(ligne.montantAdditionnel, ' €') })]),
        element('td', { classe: 'nombre' }, [rentabilite]),
      ]);
    });
    zone.replaceChildren(element('table', { classe: 'v2-tableau' }, [element('thead', {}, [entete]), element('tbody', {}, corps)]));
  };
  dessiner();
  return carte([zone]);
}

// ---------------------------------------------------------------------------
// CA additionnel mois par mois : barres empilées par emplacement
// ---------------------------------------------------------------------------
function graphiqueMensuel(parc, couleurs) {
  const largeurTotale = 1180; const hauteur = 360;
  const marge = { haut: 26, droite: 8, bas: 30, gauche: 64 };
  const series = [...Object.keys(couleurs).filter((code) => couleurs[code] !== COULEUR_AUTRES), AUTRES];
  const mois = parc.mensuel.map((ligne) => {
    const valeurs = {};
    for (const [code, valeur] of Object.entries(ligne.parEmplacement)) {
      const serie = couleurs[code] !== COULEUR_AUTRES ? code : AUTRES;
      valeurs[serie] = (valeurs[serie] ?? 0) + valeur;
    }
    const positif = series.reduce((somme, serie) => somme + Math.max(0, valeurs[serie] ?? 0), 0);
    const negatif = series.reduce((somme, serie) => somme + Math.min(0, valeurs[serie] ?? 0), 0);
    return { ...ligne, valeurs, positif, negatif, total: positif + negatif };
  });
  const maximum = Math.max(1, ...mois.map((ligne) => ligne.positif)); const minimum = Math.min(0, ...mois.map((ligne) => ligne.negatif));
  const axe = graduation(maximum - minimum, [100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000, 20000, 25000, 50000]);
  // Petits gains négatifs : on descend juste ce qu'il faut sous zéro.
  const bas = minimum < 0 ? minimum * 1.2 : 0; const haut = Math.ceil(maximum / axe.pas) * axe.pas;
  const hauteurUtile = hauteur - marge.haut - marge.bas; const largeurUtile = largeurTotale - marge.gauche - marge.droite;
  const y = (valeur) => marge.haut + (hauteurUtile * (haut - valeur)) / (haut - bas);
  const dessin = svg(largeurTotale, hauteur, 'CA additionnel mois par mois');
  for (let valeur = Math.ceil(bas / axe.pas) * axe.pas + 0; valeur <= haut; valeur += axe.pas) {
    dessin.append(elementSvg('line', { x1: marge.gauche, x2: largeurTotale - marge.droite, y1: y(valeur), y2: y(valeur),
      class: valeur === 0 ? 'v2-ligne-zero' : 'v2-grille' }));
    dessin.append(elementSvg('text', { x: marge.gauche - 8, y: y(valeur) + 4, 'text-anchor': 'end', class: 'v2-axe' }, `${nombre(valeur)} €`));
  }
  const pas = largeurUtile / mois.length; const largeurBarre = Math.min(pas * 0.62, 66);
  const info = element('div', { classe: 'v2-info', texte: 'Survolez un mois pour voir le détail par emplacement.' });
  let survol = null;
  const couleurDe = (serie) => (serie === AUTRES ? COULEUR_AUTRES : couleurs[serie]);
  mois.forEach((ligne, rang) => {
    const gauche = marge.gauche + rang * pas + (pas - largeurBarre) / 2;
    let hautCumule = 0; let basCumule = 0;
    const presentes = series.filter((serie) => Math.abs(ligne.valeurs[serie] ?? 0) >= 0.5);
    presentes.forEach((serie, position) => {
      const valeur = ligne.valeurs[serie];
      let debut; let fin;
      if (valeur >= 0) { debut = y(hautCumule + valeur); fin = y(hautCumule); hautCumule += valeur; } else { debut = y(basCumule); fin = y(basCumule + valeur); basCumule += valeur; }
      const morceau = elementSvg('rect', { x: gauche, y: debut, width: largeurBarre, rx: 2,
        height: Math.max(0, fin - debut - (position < presentes.length - 1 ? 2 : 0)) });       // 2 px de fond entre deux morceaux
      morceau.setAttribute('fill', couleurDe(serie));
      dessin.append(morceau);
    });
    dessin.append(elementSvg('text', { x: gauche + largeurBarre / 2, y: y(ligne.positif) - 7, 'text-anchor': 'middle', class: 'v2-total' },
      `${nombre(Math.round(ligne.total))} €`));
    dessin.append(elementSvg('text', { x: gauche + largeurBarre / 2, y: hauteur - 10, 'text-anchor': 'middle', class: 'v2-axe' },
      nomDuMoisCourt(ligne.mois) + (ligne.partiel ? '*' : '')));
    const zone = elementSvg('rect', { x: marge.gauche + rang * pas, y: marge.haut, width: pas, height: hauteurUtile, class: 'v2-zone' });
    zone.addEventListener('mouseenter', () => {
      survol?.remove();
      survol = elementSvg('rect', { x: gauche - 3, y: marge.haut, width: largeurBarre + 6, height: hauteurUtile, class: 'v2-survol' });
      dessin.append(survol);
      const detail = Object.entries(ligne.parEmplacement).filter(([, valeur]) => Math.abs(valeur) >= 0.5)
        .sort((premier, second) => second[1] - premier[1]);
      const morceaux = [{ gras: nomDuMoisLong(ligne.mois) }, ligne.partiel ? ' (mois incomplet)' : '',
        ` · CA additionnel ${signe(ligne.total, ' €')}`, { retour: true }];
      if (!detail.length) morceaux.push('aucune mise en avant');
      detail.forEach(([code, valeur]) => morceaux.push({ pastille: couleurs[code] ?? COULEUR_AUTRES }, `${code} ${signe(valeur, ' €')}   `));
      info.replaceChildren(...texteRiche(morceaux));
    });
    dessin.append(zone);
  });
  const legende = series.map((serie) => element('span', {}, [pastille(couleurDe(serie)), serie === AUTRES ? 'Autres emplacements' : serie]));
  return carte([
    element('div', { classe: 'v2-entete' }, [
      element('div', {}, [element('h3', { texte: 'CA additionnel mois par mois' }),
        element('div', { classe: 'sous-titre', texte: 'Ventes générées en plus par les têtes de gondole et les vitrines, tous emplacements confondus' })]),
      element('div', { classe: 'v2-legende' }, legende),
    ]),
    info, dessin,
    mois.some((ligne) => ligne.partiel) ? element('div', { classe: 'v2-note', texte: '* mois incomplet : la période commence ou se termine en cours de mois.' }) : '',
  ]);
}

function methode(parc) {
  const k = parc.indicateurs;
  const points = [
    [{ gras: 'Référence sans mise en avant' }, ' : demande de la même période l’année précédente (lissée sur 3 semaines), recalée sur le niveau '
      + 'des 4 semaines précédant la mise en avant. ', { gras: 'CA de référence' }, ' = référence × prix pratiqué la semaine.'],
    [{ gras: 'Semaines en rupture exclues' }, ` des évolutions et des gains (${k.nombreSemainesRuptureExclues} semaines-produit sur cette période).`],
    [{ gras: 'Produit sur deux emplacements la même semaine' }, ' (tête de gondole + vitrine) : compté une fois dans le global, gain partagé à parts égales entre les emplacements.'],
    [{ gras: 'Rentabilité' }, ` = CA additionnel ÷ (semaines-produit × ${nombre(k.coutSemaine)} €). Ce coût est une `, { gras: 'hypothèse' },
      ' : aucun tarif n’existe dans les données.'],
    [{ gras: 'Pas de promotion dans les données V3' }, ' : les gains mesurent l’effet de la mise en avant seule (la V2 mélangeait promo et écran).'],
  ];
  return carte([element('ul', { classe: 'v2-attention' }, points.map((morceaux) => element('li', {}, texteRiche(morceaux))))]);
}

async function contenu() {
  const parc = await lire('/analyses-v2/parc', { pharmacie: choix.pharmacie, semaines: choix.semaines });
  const couleurs = couleursDesEmplacements(parc);
  return [
    element('div', { classe: 'v2-bandeau' }, [element('h2', { texte: `Statistiques de ventes sur têtes de gondole et vitrines — ${parc.codePharmacie}` }),
      element('div', { classe: 'sous', texte: 'Analyse de l’impact merchandising' })]),
    element('div', { classe: 'v2-section', texte: 'Performance globale du parc' }), grandesCartes(parc),
    element('div', { classe: 'v2-section', texte: 'Performance par emplacement sur la période' }),
    element('div', { classe: 'sous-titre', texte: 'Cliquer un titre de colonne pour trier.' }), tableauEmplacements(parc, couleurs),
    element('div', { classe: 'v2-section', texte: 'Performance mois par mois' }), graphiqueMensuel(parc, couleurs),
    element('div', { classe: 'v2-section', texte: 'Méthode et limites' }), methode(parc),
  ];
}

export async function pageParc(zone) {
  const pharmacies = await listePharmacies();
  await pageAvecChoix(zone, (recharger) => barreDeChoix(pharmacies, recharger), contenu);
}
