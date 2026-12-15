// Page « Fiche emplacement » : la fiche d'une tête de gondole ou d'une vitrine, comme en V2 (moy_fiche_emplacement.py).
// Ventes par produit comparées à la référence, occupation semaine par semaine, diffusions de la période.

import { lire } from './api.js';
import { element, elementSvg } from './elements.js';
import {
  carte, choix, choixPeriode, choixPharmacie, classeEcart, COULEUR_AUTRES, ecart, etiquette, euros, graduation,
  grilleHorizontale, indicateurs, jourCourt, jourLong, listePharmacies, nombre, nomDuMoisCourt, PALETTE, pageAvecChoix,
  pastille, pluriel, svg, tableauV2, texteRiche,
} from './v2_outils.js';

let emplacementsConnus = { pharmacie: null, liste: [] };

async function emplacementsDe(codePharmacie) {
  if (emplacementsConnus.pharmacie !== codePharmacie) {
    emplacementsConnus = { pharmacie: codePharmacie, liste: await lire('/analyses-v2/emplacements', { pharmacie: codePharmacie }) };
  }
  return emplacementsConnus.liste;
}

function barreDeChoix(pharmacies, recharger) {
  const liste = element('select', { attributs: { 'aria-label': 'Emplacement' } }, emplacementsConnus.liste.map((emplacement) =>
    element('option', { texte: `${emplacement.codeEmplacement} — ${emplacement.libelleEmplacement} (${pluriel(emplacement.nombreDiffusions, 'diffusion')})`,
      attributs: { value: emplacement.codeEmplacement } })));
  if (choix.emplacement) liste.value = choix.emplacement;
  liste.addEventListener('change', () => { choix.emplacement = liste.value; recharger(); });
  return carte([element('div', { classe: 'v2-choix' }, [
    choixPharmacie(pharmacies, () => { choix.emplacement = null; recharger(); }),
    choixPeriode(recharger),
    element('label', { texte: 'Emplacement ' }, [liste]),
  ])]);
}

function entete(fiche) {
  const emplacement = fiche.emplacement;
  return carte([
    element('div', { classe: 'sous-titre', texte: fiche.codePharmacie }),
    element('h2', { classe: 'v2-titre', texte: `${emplacement.codeEmplacement} · ${emplacement.libelle}` }),
    element('div', { classe: 'sous-titre', texte: `${emplacement.typeEmplacement} · ${fiche.semaines.length} semaines, `
      + `du ${jourLong(fiche.debut)} au ${jourLong(fiche.fin)}` }),
  ]);
}

function blocIndicateurs(fiche) {
  const k = fiche.indicateurs;
  return indicateurs([
    { libelle: 'Produits mis en avant', valeur: [nombre(k.nombreProduits)], detail: [`${pluriel(k.nombreDiffusions, 'diffusion')} sur la période`] },
    { libelle: 'Occupation', valeur: [`${k.tauxOccupationPourcent} %`],
      detail: [`${k.nombreSemainesOccupees} semaines occupées sur ${fiche.semaines.length}`
        + (k.produitsMaximumMemeSemaine > 1 ? ` · jusqu'à ${k.produitsMaximumMemeSemaine} produits la même semaine` : '')] },
    { libelle: 'Ventes sur l’emplacement', valeur: [nombre(k.quantiteVendue)], detail: [`unités · ${euros(k.montantTtc)} TTC`] },
    { libelle: 'Écart brut', valeur: [{ texte: ecart(k.ecartBrutPourcent), classe: classeEcart(k.ecartBrutPourcent) }],
      detail: ['vs le rythme hors mise en avant de chaque produit, saisons mélangées'] },
    { libelle: 'Écart vs référence sans mise en avant', valeur: [{ texte: ecart(k.ecartReferencePourcent), classe: classeEcart(k.ecartReferencePourcent) }],
      detail: [(k.gainEstimeUnites != null ? `≈ ${k.gainEstimeUnites >= 0 ? '+' : '−'}${nombre(Math.abs(k.gainEstimeUnites))} unités · ` : '')
        + 'corrigé de la saison' + (k.nombreSemainesRupture ? ', hors semaines en rupture' : '')] },
    { libelle: 'Ruptures pendant la mise en avant', valeur: [nombre(k.nombreSemainesRupture)],
      detail: [k.nombreSemainesRupture ? `semaines-produit · ${nombre(k.ventesPerdues)} ventes perdues` : 'aucune sur la période'] },
  ]);
}

// ---------------------------------------------------------------------------
// Ventes par produit : vendu (couleur du produit) et référence (gris)
// ---------------------------------------------------------------------------
function graphiqueProduits(fiche, couleur) {
  const produits = fiche.parProduit;
  const largeurTotale = 1150; const hauteur = 330;
  const marge = { haut: 34, droite: 8, bas: 46, gauche: 48 };
  const dessin = svg(largeurTotale, hauteur, 'Ventes par produit sur l’emplacement');
  const info = element('div', { classe: 'v2-info', texte: 'Survolez un produit pour voir le détail.' });
  if (produits.length) {
    const largeurUtile = largeurTotale - marge.gauche - marge.droite; const hauteurUtile = hauteur - marge.haut - marge.bas;
    const pas = largeurUtile / produits.length; const groupe = Math.min(pas * 0.7, 120); const largeurBarre = (groupe - 2) / 2;
    const axe = graduation(Math.max(1, ...produits.map((produit) => Math.max(produit.quantiteVendue, produit.reference))));
    const y = (valeur) => marge.haut + hauteurUtile * (1 - valeur / axe.maximum);
    grilleHorizontale(dessin, axe, y, marge.gauche, largeurTotale - marge.droite);
    let cadre = null;
    produits.forEach((produit, rang) => {
      const gauche = marge.gauche + rang * pas + (pas - groupe) / 2;
      const barre = (debut, valeur, classe, teinte) => {
        const hauteurBarre = Math.max(0, y(0) - y(valeur)); const arrondi = Math.min(4, hauteurBarre / 2, largeurBarre / 2);
        // Coins arrondis en haut seulement (le bas est posé sur la ligne de base).
        const chemin = elementSvg('path', { d: `M${debut},${y(0)} V${y(valeur) + arrondi} Q${debut},${y(valeur)} ${debut + arrondi},${y(valeur)} `
          + `H${debut + largeurBarre - arrondi} Q${debut + largeurBarre},${y(valeur)} ${debut + largeurBarre},${y(valeur) + arrondi} V${y(0)} Z`,
        class: classe });
        if (teinte) chemin.setAttribute('fill', teinte);
        dessin.append(chemin);
      };
      barre(gauche, produit.quantiteVendue, '', couleur[produit.codeProduit]);
      barre(gauche + largeurBarre + 2, produit.reference, 'v2-barre-reference');
      // Étiquette : l'écart, ou « rupture » quand toutes les semaines étaient en rupture.
      const texte = produit.ecartReferencePourcent != null ? ecart(produit.ecartReferencePourcent)
        : produit.nombreSemainesRupture ? 'rupture' : null;
      if (texte) {
        const classeTexte = produit.ecartReferencePourcent != null && produit.ecartReferencePourcent >= 0
          ? 'v2-etiquette-positive' : 'v2-etiquette-negative';
        etiquette(dessin, gauche + groupe / 2, y(Math.max(produit.quantiteVendue, produit.reference)) - 24, texte, classeTexte, 'v2-etiquette-grise');
      }
      // Libellé sous les barres s'il y a la place ; sinon le code seul (le libellé est dans le tableau).
      if (pas >= 90) {
        const libelle = produit.libelle.length > 24 ? `${produit.libelle.slice(0, 23)}…` : produit.libelle;
        dessin.append(elementSvg('text', { x: gauche + groupe / 2, y: hauteur - 26, 'text-anchor': 'middle', class: 'v2-axe-texte' }, libelle));
      }
      dessin.append(elementSvg('text', { x: gauche + groupe / 2, y: hauteur - 11, 'text-anchor': 'middle', class: 'v2-axe' },
        pas >= 60 ? produit.codeProduit : produit.codeProduit.slice(4)));
      const zone = elementSvg('rect', { x: marge.gauche + rang * pas, y: marge.haut - 28, width: pas, height: hauteurUtile + 28, class: 'v2-zone' });
      zone.addEventListener('mouseenter', () => {
        cadre?.remove();
        cadre = elementSvg('rect', { x: gauche - 4, y: marge.haut - 30, width: groupe + 8, height: hauteurUtile + 30, rx: 6, class: 'v2-cadre' });
        dessin.append(cadre);
        info.replaceChildren(...texteRiche([{ pastille: couleur[produit.codeProduit] }, { gras: `${produit.codeProduit} · ${produit.libelle}` },
          ` · ${pluriel(produit.nombreDiffusions, 'diffusion')}, ${pluriel(produit.nombreSemaines, 'semaine')} sur l’emplacement · `
          + `${nombre(produit.quantiteVendue)} unités vendues (${euros(produit.montantTtc)} TTC) · référence ${nombre(produit.reference, 1)} · écart corrigé `,
          { texte: ecart(produit.ecartReferencePourcent), classe: classeEcart(produit.ecartReferencePourcent) }, { retour: true },
          `rythme habituel hors mise en avant ${nombre(produit.moyenneHorsDiffusion, 1)} / sem. · écart brut `,
          { texte: ecart(produit.ecartBrutPourcent), classe: classeEcart(produit.ecartBrutPourcent) },
          produit.nombreSemainesRupture ? { texte: ` · ${pluriel(produit.nombreSemainesRupture, 'semaine')} en rupture, ${produit.ventesPerdues} ventes perdues`, classe: 'negatif' } : '']));
      });
      dessin.append(zone);
    });
    dessin.append(elementSvg('line', { x1: marge.gauche, x2: largeurTotale - marge.droite, y1: y(0), y2: y(0), class: 'v2-ligne-zero' }));
  }
  const tableau = tableauV2([
    { titre: 'Produit', valeur: (produit) => [{ pastille: couleur[produit.codeProduit] }, `${produit.codeProduit} · ${produit.libelle}`] },
    { titre: 'Diffusions', nombre: true, valeur: (produit) => produit.nombreDiffusions },
    { titre: 'Semaines', nombre: true, valeur: (produit) => produit.nombreSemaines },
    { titre: 'Vendu', nombre: true, valeur: (produit) => nombre(produit.quantiteVendue) },
    { titre: 'CA TTC', nombre: true, valeur: (produit) => euros(produit.montantTtc) },
    { titre: 'Réf.', nombre: true, valeur: (produit) => nombre(produit.reference, 1) },
    { titre: 'Écart corrigé', nombre: true, classe: (produit) => classeEcart(produit.ecartReferencePourcent),
      valeur: (produit) => [{ gras: ecart(produit.ecartReferencePourcent) }] },
    { titre: 'Rythme hors mise en avant', nombre: true, valeur: (produit) => nombre(produit.moyenneHorsDiffusion, 1) },
    { titre: 'Écart brut', nombre: true, classe: (produit) => classeEcart(produit.ecartBrutPourcent), valeur: (produit) => ecart(produit.ecartBrutPourcent) },
    { titre: 'Conditions', valeur: (produit) => (produit.nombreSemainesRupture
      ? [element('span', { classe: 'v2-badge v2-badge-rupture', texte: 'rupture' })] : ['—']) },
  ], produits, 'Aucun produit mis en avant sur la période.');
  return carte([
    element('div', { classe: 'v2-entete' }, [
      element('div', {}, [element('h3', { texte: 'Ventes par produit sur l’emplacement' }),
        element('div', { classe: 'sous-titre', texte: 'Unités vendues pendant les semaines sur l’emplacement, comparées à la référence sans mise en avant · étiquette = écart' })]),
      element('div', { classe: 'v2-legende' }, [
        element('span', {}, [pastille(PALETTE[0], 'v2-carre'), 'Vendu sur l’emplacement (couleur du produit)']),
        element('span', {}, [element('i', { classe: 'v2-carre v2-carre-reference' }), 'Référence sans mise en avant']),
      ]),
    ]),
    info, produits.length ? dessin : '', tableau,
  ]);
}

// ---------------------------------------------------------------------------
// Occupation hebdomadaire : barres empilées par produit
// ---------------------------------------------------------------------------
function graphiqueOccupation(fiche, couleur, libelles) {
  const semaines = fiche.semaines;
  const largeurTotale = 1150; const hauteur = 340;
  const marge = { haut: 12, droite: 8, bas: 30, gauche: 44 };
  const largeurUtile = largeurTotale - marge.gauche - marge.droite; const hauteurUtile = hauteur - marge.haut - marge.bas;
  const pas = largeurUtile / semaines.length; const largeurBarre = pas * 0.8;
  const totaux = semaines.map((semaine) => semaine.produits.reduce((somme, produit) => somme + produit.quantiteVendue, 0));
  const axe = graduation(Math.max(1, ...totaux, ...semaines.map((semaine) => semaine.reference ?? 0)));
  const y = (valeur) => marge.haut + hauteurUtile * (1 - valeur / axe.maximum);
  const dessin = svg(largeurTotale, hauteur, 'Occupation hebdomadaire de l’emplacement');
  grilleHorizontale(dessin, axe, y, marge.gauche, largeurTotale - marge.droite);
  const info = element('div', { classe: 'v2-info', texte: 'Survolez une semaine pour voir le détail.' });
  let survol = null; let moisPrecedent = null;
  semaines.forEach((semaine, rang) => {
    const gauche = marge.gauche + rang * pas + (pas - largeurBarre) / 2;
    let cumul = 0;
    semaine.produits.forEach((produit, position) => {
      const morceau = elementSvg('rect', { x: gauche, y: y(cumul + produit.quantiteVendue), width: largeurBarre,
        height: Math.max(0, y(cumul) - y(cumul + produit.quantiteVendue)), rx: position === semaine.produits.length - 1 ? 2 : 0 });
      morceau.setAttribute('fill', couleur[produit.codeProduit]);
      dessin.append(morceau);
      // 2 px de fond entre deux produits empilés.
      if (position > 0) dessin.append(elementSvg('rect', { x: gauche, y: y(cumul) - 1, width: largeurBarre, height: 2, class: 'v2-separateur' }));
      cumul += produit.quantiteVendue;
    });
    if (semaine.reference != null) {
      dessin.append(elementSvg('line', { x1: gauche - 1, x2: gauche + largeurBarre + 1, y1: y(semaine.reference), y2: y(semaine.reference), class: 'v2-reference' }));
    }
    const zone = elementSvg('rect', { x: marge.gauche + rang * pas, y: marge.haut, width: pas, height: hauteurUtile, class: 'v2-zone' });
    zone.addEventListener('mouseenter', () => {
      survol?.remove();
      survol = elementSvg('rect', { x: gauche - 1.5, y: marge.haut, width: largeurBarre + 3, height: hauteurUtile, class: 'v2-survol' });
      dessin.append(survol);
      const morceaux = [{ gras: `Semaine du ${jourLong(semaine.semaine)}` }, ' · '];
      if (semaine.produits.length) {
        semaine.produits.forEach((produit, position) => {
          if (position) morceaux.push(' · ');
          morceaux.push({ pastille: couleur[produit.codeProduit] }, `${libelles[produit.codeProduit]} : ${pluriel(produit.quantiteVendue, 'unité')}`);
          if (produit.rupture) morceaux.push({ texte: ' (rupture)', classe: 'negatif' });
        });
        if (semaine.reference != null) {
          morceaux.push(` · référence ≈ ${nombre(semaine.reference, 1)} (${ecart(semaine.reference > 0 ? (totaux[rang] / semaine.reference - 1) * 100 : null)})`);
        }
      } else {
        morceaux.push('emplacement libre (aucun produit mis en avant)');
      }
      info.replaceChildren(...texteRiche(morceaux));
    });
    dessin.append(zone);
    const mois = semaine.semaine.slice(0, 7);
    if (mois !== moisPrecedent) {
      dessin.append(elementSvg('text', { x: gauche + largeurBarre / 2, y: hauteur - 10, 'text-anchor': 'middle', class: 'v2-axe' }, nomDuMoisCourt(mois)));
      moisPrecedent = mois;
    }
  });
  dessin.append(elementSvg('line', { x1: marge.gauche, x2: largeurTotale - marge.droite, y1: y(0), y2: y(0), class: 'v2-ligne-zero' }));
  const legende = fiche.parProduit.slice(0, PALETTE.length).map((produit) =>
    element('span', {}, [pastille(couleur[produit.codeProduit], 'v2-carre'), produit.libelle]));
  if (fiche.parProduit.length > PALETTE.length) legende.push(element('span', {}, [pastille(COULEUR_AUTRES, 'v2-carre'), 'Autres produits']));
  legende.push(element('span', {}, [element('i', { classe: 'v2-tirets' }), 'Référence sans mise en avant']));
  return carte([
    element('div', { classe: 'v2-entete' }, [
      element('div', {}, [element('h3', { texte: 'Occupation hebdomadaire' }),
        element('div', { classe: 'sous-titre', texte: 'Unités vendues par les produits présents sur l’emplacement, semaine par semaine' })]),
      element('div', { classe: 'v2-legende' }, legende),
    ]),
    info, dessin,
  ]);
}

function tableauDiffusions(fiche, couleur) {
  return carte([
    element('h3', { texte: 'Diffusions de la période' }),
    element('div', { classe: 'sous-titre', texte: 'Écart = ventes des semaines mises en avant / référence sans mise en avant − 1' }),
    tableauV2([
      { titre: 'Période', valeur: (ligne) => [`${jourCourt(ligne.dateDebut)} → ${jourCourt(ligne.dateFin)}`, { retour: true },
        { texte: `${ligne.nombreSemaines} sem.`, classe: 'sous-titre' }] },
      { titre: 'Produit · campagne', valeur: (ligne) => [{ pastille: couleur[ligne.codeProduit] }, `${ligne.codeProduit} · ${ligne.libelle}`,
        { retour: true }, { texte: ligne.campagne ?? 'choix du pharmacien', classe: 'sous-titre' }] },
      { titre: 'Vendu', nombre: true, valeur: (ligne) => nombre(ligne.quantiteVendue) },
      { titre: 'Réf.', nombre: true, valeur: (ligne) => nombre(ligne.reference, 1) },
      { titre: 'Écart', nombre: true, classe: (ligne) => classeEcart(ligne.ecartPourcent), valeur: (ligne) => [{ gras: ecart(ligne.ecartPourcent) }] },
      { titre: 'Conditions', valeur: (ligne) => {
        const badges = [];
        if (ligne.rupture) badges.push(element('span', { classe: 'v2-badge v2-badge-rupture', texte: 'rupture' }));
        if (ligne.aussiAilleurs) badges.push(element('span', { classe: 'v2-badge v2-badge-vitrine', texte: 'aussi ailleurs' }));
        return badges.length ? badges : ['—'];
      } },
    ], fiche.diffusions, 'Aucune diffusion sur la période.'),
  ]);
}

function pointsAttention(fiche) {
  const k = fiche.indicateurs;
  const points = [];
  if (!k.nombreDiffusions) points.push(['Aucune diffusion sur la période : impossible de mesurer l’effet de l’emplacement.']);
  const ailleurs = fiche.diffusions.filter((ligne) => ligne.aussiAilleurs).length;
  if (ailleurs) {
    points.push([{ gras: 'Mises en avant simultanées :' }, ` ${pluriel(ailleurs, 'diffusion')} tombe${ailleurs > 1 ? 'nt' : ''} la même semaine `
      + 'qu’une mise en avant du même produit sur un autre emplacement. L’effet propre de cet emplacement ne peut pas être isolé.']);
  }
  if (k.produitsMaximumMemeSemaine > 1) {
    points.push([{ gras: 'Emplacement partagé :' }, ` jusqu'à ${k.produitsMaximumMemeSemaine} produits la même semaine. `
      + 'Les produits se partagent l’attention : l’effet d’une diffusion dépend aussi de ses voisins.']);
  }
  if (k.nombreSemainesRupture) {
    points.push([{ gras: 'Ruptures :' }, ` ${pluriel(k.nombreSemainesRupture, 'semaine-produit')} en rupture pendant une mise en avant `
      + `(${nombre(k.ventesPerdues)} ventes perdues). Elles sont exclues de l’écart corrigé. Vérifier le stock avant de programmer l’emplacement.`]);
  }
  const contraires = fiche.parProduit.filter((produit) => produit.ecartBrutPourcent != null && produit.ecartReferencePourcent != null
    && Math.sign(produit.ecartBrutPourcent) !== Math.sign(produit.ecartReferencePourcent));
  if (contraires.length) {
    points.push([{ gras: 'Saisonnalité :' }, ` pour ${contraires.map((produit) => produit.libelle).join(', ')}, l’écart brut et l’écart corrigé `
      + 'sont de signes opposés. Le produit a été mis en avant hors de sa saison forte (ou en pleine saison) : seul l’écart corrigé tient compte de la période.']);
  }
  points.push([{ gras: 'Écart brut vs écart corrigé :' }, ` l’écart brut (${ecart(k.ecartBrutPourcent)}) compare chaque produit à son rythme `
    + `moyen hors mise en avant. L’écart corrigé (${ecart(k.ecartReferencePourcent)}) le compare à la même période de l’année précédente, recalée au niveau actuel.`]);
  return carte([element('h3', { texte: 'Points d’attention pour l’interprétation' }),
    element('ul', { classe: 'v2-attention' }, points.map((morceaux) => element('li', {}, texteRiche(morceaux))))]);
}

async function contenu() {
  const emplacements = await emplacementsDe(choix.pharmacie);
  if (!emplacements.some((emplacement) => emplacement.codeEmplacement === choix.emplacement)) {
    choix.emplacement = emplacements[0]?.codeEmplacement ?? null;
  }
  if (!choix.emplacement) return [carte([element('p', { texte: 'Aucun emplacement dans cette pharmacie.' })])];
  const fiche = await lire('/analyses-v2/fiche-emplacement', { pharmacie: choix.pharmacie, emplacement: choix.emplacement, semaines: choix.semaines });
  // Couleur de chaque produit : ordre du tableau par produit (les 8 premiers), gris au-delà.
  const couleur = {}; const libelles = {};
  fiche.parProduit.forEach((produit, rang) => { couleur[produit.codeProduit] = PALETTE[rang] ?? COULEUR_AUTRES; libelles[produit.codeProduit] = produit.libelle; });
  return [entete(fiche), blocIndicateurs(fiche), graphiqueProduits(fiche, couleur), graphiqueOccupation(fiche, couleur, libelles),
    tableauDiffusions(fiche, couleur), pointsAttention(fiche)];
}

export async function pageFicheEmplacement(zone) {
  const pharmacies = await listePharmacies();
  await emplacementsDe(choix.pharmacie);
  await pageAvecChoix(zone, (recharger) => barreDeChoix(pharmacies, async () => {
    await emplacementsDe(choix.pharmacie);
    recharger();
  }), contenu, true);
}
