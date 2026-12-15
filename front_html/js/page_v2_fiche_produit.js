// Page « Fiche produit » : la fiche produit de la V2 (moy_ventes_produit.py), lue dans l'API.
// Ventes par semaine, bandes de mise en avant, référence sans mise en avant, ventes par mois, diffusions.

import { lire } from './api.js';
import { element, elementSvg } from './elements.js';
import {
  carte, choix, choixPeriode, choixPharmacie, classeEcart, ecart, etiquette, euros, graduation, grilleHorizontale,
  indicateurs, jourCourt, jourLong, listePharmacies, nombre, nomDuMoisCourt, nomDuMoisLong, pageAvecChoix, pluriel,
  svg, tableauV2, texteRiche,
} from './v2_outils.js';

const SEMAINES_APRES = 4;
const LIBELLES_STATUT = { diffusee: 'semaine mise en avant', apres: `${SEMAINES_APRES} semaines après une mise en avant`,
  hors: 'hors mise en avant' };

// ---------------------------------------------------------------------------
// Choix : pharmacie, période, produit (recherche)
// ---------------------------------------------------------------------------
function barreDeChoix(pharmacies, recharger) {
  const champ = element('input', { attributs: { type: 'search', placeholder: 'Chercher un produit (code ou libellé)',
    'aria-label': 'Chercher un produit' } });
  const resultats = element('div', { classe: 'v2-resultats' });
  let attente = null;
  champ.addEventListener('input', () => {
    clearTimeout(attente);
    const texte = champ.value.trim();
    if (texte.length < 2) { resultats.replaceChildren(); return; }
    // On attend que la frappe s'arrête avant d'interroger l'API.
    attente = setTimeout(async () => {
      try {
        const produits = await lire('/analyses-v2/produits', { pharmacie: choix.pharmacie, texte, nombre: 12 });
        resultats.replaceChildren(...(produits.length ? produits.map((produit) => {
          const bouton = element('button', { classe: 'v2-resultat', attributs: { type: 'button' } }, texteRiche([
            { gras: produit.codeProduit }, ` ${produit.libelle} `,
            { texte: `· ${produit.categorie} · ${pluriel(produit.nombreDiffusions, 'mise')} en avant`, classe: 'sous-titre' }]));
          bouton.addEventListener('click', () => { choix.produit = produit.codeProduit; recharger(); });
          return bouton;
        }) : [element('p', { classe: 'sous-titre', texte: 'Aucun produit trouvé dans cette pharmacie.' })]));
      } catch (erreur) {
        resultats.replaceChildren(element('p', { classe: 'erreur', texte: erreur.message }));
      }
    }, 250);
  });
  return carte([element('div', { classe: 'v2-choix' }, [
    choixPharmacie(pharmacies, () => { choix.produit = null; recharger(); }),
    choixPeriode(recharger),
    element('div', { classe: 'v2-recherche' }, [champ, resultats]),
  ])]);
}

// ---------------------------------------------------------------------------
// En-tête et indicateurs
// ---------------------------------------------------------------------------
function entete(fiche) {
  const produit = fiche.produit;
  return carte([
    element('div', { classe: 'sous-titre', texte: fiche.codePharmacie }),
    element('h2', { classe: 'v2-titre', texte: `${produit.codeProduit} · ${produit.libelle}` }),
    element('div', { classe: 'sous-titre', texte: `${produit.categorie} · ${produit.marque} · fournisseur ${produit.codeFournisseur} · `
      + `${nombre(produit.prixVenteTtc, 2)} € TTC · ${fiche.semaines.length} semaines, du ${jourLong(fiche.debut)} au ${jourLong(fiche.fin)}` }),
  ]);
}

function blocIndicateurs(fiche) {
  const k = fiche.indicateurs;
  const enRupture = k.nombreSemainesDiffusionEnRupture;
  return indicateurs([
    { libelle: 'CA TTC', valeur: [euros(k.montantTtc)], detail: [`dont ${euros(k.montantPendantDiffusion)} en semaines mises en avant`] },
    { libelle: 'Unités vendues', valeur: [nombre(k.quantiteVendue)],
      detail: [`${nombre(k.quantiteVendue / fiche.semaines.length, 1)} par semaine en moyenne`] },
    // Diffusions = mises en avant ; semaines = semaines DIFFÉRENTES (tête de gondole et vitrine la même semaine = 1).
    { libelle: 'Mises en avant', valeur: [nombre(k.nombreDiffusions)],
      detail: [`${k.nombreDiffusionsTeteDeGondole} en tête de gondole`
        + (k.nombreDiffusionsVitrine ? ` + ${k.nombreDiffusionsVitrine} en vitrine` : '')
        + ` · ${pluriel(k.nombreSemainesDiffusion, 'semaine')} différente${k.nombreSemainesDiffusion > 1 ? 's' : ''}`] },
    { libelle: 'Ventes hebdo : mise en avant / hors', valeur: [`${nombre(k.moyenneSemaineDiffusion, 1)} / ${nombre(k.moyenneSemaineHorsDiffusion, 1)}`],
      detail: ['écart brut ', { texte: ecart(k.ecartBrutPourcent), classe: classeEcart(k.ecartBrutPourcent) }, ', non corrigé de la saison'] },
    { libelle: 'Écart vs référence sans mise en avant',
      valeur: [{ texte: ecart(k.ecartReferencePourcent), classe: classeEcart(k.ecartReferencePourcent) }],
      detail: ['corrigé de la saisonnalité (année précédente)'
        + (enRupture ? ` · hors ${pluriel(enRupture, 'semaine')} en rupture` : '')] },
    { libelle: 'Ruptures de stock', valeur: [nombre(k.nombreSemainesRupture)],
      detail: [k.nombreSemainesRupture ? `semaines · ${nombre(k.ventesPerdues)} ventes perdues` : 'aucune sur la période'] },
  ]);
}

// ---------------------------------------------------------------------------
// Graphique hebdomadaire
// ---------------------------------------------------------------------------
function graphiqueHebdomadaire(fiche) {
  const largeurTotale = 1150; const hauteur = 420;
  const marge = { haut: 64, droite: 8, bas: 34, gauche: 40 };
  const semaines = fiche.semaines;
  const largeurUtile = largeurTotale - marge.gauche - marge.droite;
  const hauteurUtile = hauteur - marge.haut - marge.bas;
  const pas = largeurUtile / semaines.length; const largeurBarre = pas * 0.84;
  const x = (rang) => marge.gauche + rang * pas;
  const axe = graduation(Math.max(1, ...semaines.map((semaine) => Math.max(semaine.quantiteVendue, semaine.reference ?? 0))));
  const y = (valeur) => marge.haut + hauteurUtile * (1 - valeur / axe.maximum);
  const rangDeSemaine = Object.fromEntries(semaines.map((semaine, rang) => [semaine.semaine, rang]));
  const dessin = svg(largeurTotale, hauteur, 'Ventes hebdomadaires et mises en avant');
  grilleHorizontale(dessin, axe, y, marge.gauche, largeurTotale - marge.droite);

  // Bandes de mise en avant ; étiquettes sur deux étages si deux bandes sont proches.
  const finEtage = [-Infinity, -Infinity];
  for (const bande of fiche.bandes) {
    const debut = x(rangDeSemaine[bande.debut]) - pas * 0.04;
    const fin = x(rangDeSemaine[bande.fin]) + pas * 0.88;
    dessin.append(elementSvg('rect', { x: debut, y: marge.haut - 40, width: fin - debut, height: hauteurUtile + 40, class: 'v2-bande' }));
    if (bande.ecartPourcent != null) {
      const texte = ecart(bande.ecartPourcent);
      const centre = (debut + fin) / 2; const largeurEtiquette = texte.length * 7 + 14;
      const etage = centre - largeurEtiquette / 2 > finEtage[0] + 4 ? 0 : 1;
      finEtage[etage] = centre + largeurEtiquette / 2;
      etiquette(dessin, centre, marge.haut - 34 + etage * 22, texte);
    }
  }

  const info = element('div', { classe: 'v2-info', texte: 'Survolez une barre pour voir le détail de la semaine.' });
  let barreChoisie = null; let moisPrecedent = null;
  semaines.forEach((semaine, rang) => {
    const gauche = x(rang);
    const barre = elementSvg('rect', { x: gauche, y: y(semaine.quantiteVendue), width: largeurBarre, rx: 1.5,
      height: Math.max(0, y(0) - y(semaine.quantiteVendue)),
      class: semaine.statut === 'diffusee' ? 'v2-barre-diffusee' : 'v2-barre-hors' });
    dessin.append(barre);
    if (semaine.reference != null) {
      dessin.append(elementSvg('line', { x1: gauche - 1, x2: gauche + largeurBarre + 1, y1: y(semaine.reference),
        y2: y(semaine.reference), class: 'v2-reference' }));
    }
    const zone = elementSvg('rect', { x: gauche - (pas - largeurBarre) / 2, y: marge.haut, width: pas, height: hauteurUtile, class: 'v2-zone' });
    zone.addEventListener('mouseenter', () => {
      if (barreChoisie) barreChoisie.classList.remove('v2-barre-choisie');
      barre.classList.add('v2-barre-choisie'); barreChoisie = barre;
      const morceaux = [{ gras: `Semaine du ${jourLong(semaine.semaine)}` },
        ` · ${pluriel(semaine.quantiteVendue, 'unité')} vendue${semaine.quantiteVendue > 1 ? 's' : ''} · ${euros(semaine.montantTtc)} TTC · ${LIBELLES_STATUT[semaine.statut]}`];
      if (semaine.reference != null) {
        const ecartSemaine = semaine.reference > 0 ? Math.round((semaine.quantiteVendue / semaine.reference - 1) * 100) : null;
        morceaux.push(` · référence sans mise en avant ≈ ${nombre(semaine.reference, 1)}${ecartSemaine != null ? ` (${ecart(ecartSemaine)})` : ''}`);
      }
      if (semaine.rupture) morceaux.push(' · ', { texte: `rupture de stock, ${semaine.ventesPerdues} ventes perdues`, classe: 'negatif' });
      info.replaceChildren(...texteRiche(morceaux));
    });
    dessin.append(zone);
    const mois = semaine.semaine.slice(0, 7);
    if (mois !== moisPrecedent) {
      dessin.append(elementSvg('text', { x: gauche + largeurBarre / 2, y: hauteur - 10, 'text-anchor': 'middle', class: 'v2-axe' },
        nomDuMoisCourt(mois)));
      moisPrecedent = mois;
    }
  });
  dessin.append(elementSvg('line', { x1: marge.gauche, x2: largeurTotale - marge.droite, y1: y(0), y2: y(0), class: 'v2-ligne-zero' }));

  return carte([
    element('div', { classe: 'v2-entete' }, [
      element('div', {}, [element('h3', { texte: 'Ventes hebdomadaires et périodes de mise en avant' }),
        element('div', { classe: 'sous-titre', texte: 'Unités vendues par semaine · les bandes orange marquent les passages en tête de gondole ou en vitrine' })]),
      element('div', { classe: 'v2-legende' }, [
        element('span', {}, [element('i', { classe: 'v2-carre v2-carre-diffusee' }), 'Semaine mise en avant']),
        element('span', {}, [element('i', { classe: 'v2-carre v2-carre-hors' }), 'Hors mise en avant']),
        element('span', {}, [element('i', { classe: 'v2-tirets' }), 'Référence sans mise en avant']),
      ]),
    ]),
    info, dessin,
  ]);
}

// ---------------------------------------------------------------------------
// Graphique mensuel
// ---------------------------------------------------------------------------
function graphiqueMensuel(fiche) {
  const largeurTotale = 560; const hauteur = 300;
  const marge = { haut: 10, droite: 6, bas: 30, gauche: 44 };
  const mois = fiche.mois;
  const largeurUtile = largeurTotale - marge.gauche - marge.droite;
  const hauteurUtile = hauteur - marge.haut - marge.bas;
  const pas = largeurUtile / mois.length; const largeurBarre = pas * 0.72;
  const axe = graduation(Math.max(1, ...mois.map((ligne) => ligne.quantiteTotale)));
  const y = (valeur) => marge.haut + hauteurUtile * (1 - valeur / axe.maximum);
  const dessin = svg(largeurTotale, hauteur, 'Ventes mensuelles');
  grilleHorizontale(dessin, axe, y, marge.gauche, largeurTotale - marge.droite);
  const info = element('div', { classe: 'v2-info', texte: 'Survolez un mois pour voir le détail.' });
  let cadre = null;
  mois.forEach((ligne, rang) => {
    const gauche = marge.gauche + rang * pas + (pas - largeurBarre) / 2;
    const sans = ligne.quantiteTotale - ligne.quantiteAvecDiffusion;
    const partiel = ligne.partiel ? ' v2-partiel' : '';
    dessin.append(elementSvg('rect', { x: gauche, y: y(sans), width: largeurBarre, height: y(0) - y(sans), rx: 1.5, class: `v2-barre-hors${partiel}` }));
    if (ligne.quantiteAvecDiffusion > 0) {
      dessin.append(elementSvg('rect', { x: gauche, y: y(ligne.quantiteTotale), width: largeurBarre, rx: 1.5,
        height: y(sans) - y(ligne.quantiteTotale), class: `v2-barre-diffusee${partiel}` }));
    }
    dessin.append(elementSvg('text', { x: gauche + largeurBarre / 2, y: hauteur - 12, 'text-anchor': 'middle', class: 'v2-axe' },
      nomDuMoisCourt(ligne.mois) + (ligne.partiel ? '*' : '')));
    const zone = elementSvg('rect', { x: marge.gauche + rang * pas, y: marge.haut, width: pas, height: hauteurUtile, class: 'v2-zone' });
    zone.addEventListener('mouseenter', () => {
      cadre?.remove();
      cadre = elementSvg('rect', { x: gauche - 1, y: y(ligne.quantiteTotale) - 1, width: largeurBarre + 2,
        height: y(0) - y(ligne.quantiteTotale) + 2, rx: 2, class: 'v2-cadre' });
      dessin.append(cadre);
      const autres = ligne.nombreSemaines - ligne.nombreSemainesDiffusion;
      info.replaceChildren(...texteRiche([{ gras: nomDuMoisLong(ligne.mois) }, ligne.partiel ? ' (mois incomplet)' : '',
        ` · ${nombre(ligne.quantiteTotale)} unités · ${euros(ligne.montantTtc)} TTC · ${pluriel(ligne.nombreSemaines, 'semaine')}`,
        { retour: true },
        ligne.nombreSemainesDiffusion
          ? `dont ${nombre(ligne.quantiteAvecDiffusion)} unités sur ${pluriel(ligne.nombreSemainesDiffusion, 'semaine')} mise${ligne.nombreSemainesDiffusion > 1 ? 's' : ''} en avant `
            + `(${nombre(ligne.quantiteAvecDiffusion / ligne.nombreSemainesDiffusion, 1)} / sem.) et ${nombre(sans)} sur les autres `
            + `(${nombre(autres ? sans / autres : 0, 1)} / sem.)`
          : 'aucune semaine mise en avant']));
    });
    dessin.append(zone);
  });
  dessin.append(elementSvg('line', { x1: marge.gauche, x2: largeurTotale - marge.droite, y1: y(0), y2: y(0), class: 'v2-ligne-zero' }));
  return carte([
    element('h3', { texte: 'Ventes mensuelles' }),
    element('div', { classe: 'sous-titre', texte: 'Unités vendues pendant les semaines mises en avant et les autres semaines du mois' }),
    element('div', { classe: 'v2-legende' }, [
      element('span', {}, [element('i', { classe: 'v2-carre v2-carre-hors' }), 'Semaines sans mise en avant']),
      element('span', {}, [element('i', { classe: 'v2-carre v2-carre-diffusee' }), 'Semaines mises en avant']),
    ]),
    info, dessin,
    mois.some((ligne) => ligne.partiel)
      ? element('div', { classe: 'v2-note', texte: '* mois incomplet : la période commence ou se termine en cours de mois.' }) : '',
  ]);
}

// ---------------------------------------------------------------------------
// Diffusions et points d'attention
// ---------------------------------------------------------------------------
function tableauDiffusions(fiche) {
  return carte([
    element('h3', { texte: 'Mises en avant de la période' }),
    element('div', { classe: 'sous-titre', texte: 'Écart = ventes des semaines mises en avant / référence sans mise en avant − 1' }),
    tableauV2([
      { titre: 'Période', valeur: (ligne) => [`${jourCourt(ligne.dateDebut)} → ${jourCourt(ligne.dateFin)}`, { retour: true },
        { texte: `${ligne.nombreSemaines} sem.`, classe: 'sous-titre' }] },
      { titre: 'Emplacement · campagne', valeur: (ligne) => [ligne.emplacement, { retour: true },
        { texte: ligne.campagne ?? 'choix du pharmacien', classe: 'sous-titre' }] },
      { titre: 'Vendu', nombre: true, valeur: (ligne) => nombre(ligne.quantiteVendue) },
      { titre: 'Réf.', nombre: true, valeur: (ligne) => nombre(ligne.reference, 1) },
      { titre: 'Écart', nombre: true, classe: (ligne) => classeEcart(ligne.ecartPourcent), valeur: (ligne) => [{ gras: ecart(ligne.ecartPourcent) }] },
      { titre: 'Conditions', valeur: (ligne) => {
        const badges = [];
        if (ligne.typeEmplacement === 'Vitrine') badges.push(element('span', { classe: 'v2-badge v2-badge-vitrine', texte: 'vitrine' }));
        if (ligne.rupture) badges.push(element('span', { classe: 'v2-badge v2-badge-rupture', texte: 'rupture' }));
        return badges.length ? badges : ['—'];
      } },
    ], fiche.diffusions, 'Aucune mise en avant sur la période.'),
  ]);
}

function pointsAttention(fiche) {
  const k = fiche.indicateurs;
  const points = [];
  if (k.nombreDiffusions === 0) points.push(['Aucune mise en avant sur la période : impossible d’en mesurer l’effet.']);
  const parSemaine = {};
  fiche.diffusions.forEach((ligne) => { parSemaine[ligne.dateDebut] = (parSemaine[ligne.dateDebut] ?? 0) + 1; });
  if (Object.values(parSemaine).some((nombreDiffusions) => nombreDiffusions > 1)) {
    points.push([{ gras: 'Mises en avant simultanées :' }, ' le produit passe en même temps en tête de gondole et en vitrine. '
      + 'L’effet propre de chaque emplacement ne peut pas être isolé : le tableau affiche le même écart pour les deux.']);
  }
  if (k.nombreSemainesDiffusionEnRupture) {
    points.push([{ gras: 'Mise en avant pendant une rupture :' }, ` ${pluriel(k.nombreSemainesDiffusionEnRupture, 'semaine')} en avant `
      + 'alors que le produit était en rupture. Ces semaines sont exclues de l’écart à la référence. '
      + 'Côté métier, c’est une mise en avant perdue : vérifier le stock avant de programmer l’emplacement.']);
  }
  if (k.nombreSemainesRupture) {
    points.push([{ gras: 'Ruptures :' }, ` ${pluriel(k.nombreSemainesRupture, 'semaine')} en rupture (${nombre(k.ventesPerdues)} ventes perdues). `
      + 'Les ventes de ces semaines sous-estiment la demande réelle.']);
  }
  points.push([{ gras: 'Écart brut vs écart corrigé :' }, ` l’écart brut (${ecart(k.ecartBrutPourcent)}) compare aux semaines hors mise en avant `
    + `de toute la période, saisons mélangées. L’écart à la référence (${ecart(k.ecartReferencePourcent)}) compare à la même période `
    + 'de l’année précédente, recalée au niveau actuel.']);
  return carte([element('h3', { texte: 'Points d’attention pour l’interprétation' }),
    element('ul', { classe: 'v2-attention' }, points.map((morceaux) => element('li', {}, texteRiche(morceaux))))]);
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------
async function contenu() {
  if (!choix.produit) {
    const plusMisEnAvant = await lire('/analyses-v2/produits', { pharmacie: choix.pharmacie, nombre: 1 });
    choix.produit = plusMisEnAvant[0]?.codeProduit ?? null;
    if (!choix.produit) return [carte([element('p', { texte: 'Aucun produit dans cette pharmacie.' })])];
  }
  let fiche;
  try {
    fiche = await lire('/analyses-v2/fiche-produit', { pharmacie: choix.pharmacie, produit: choix.produit, semaines: choix.semaines });
  } catch (erreur) {
    // Produit absent de cette pharmacie : on prend son produit le plus mis en avant.
    if (erreur.statut !== 404) throw erreur;
    choix.produit = null;
    return contenu();
  }
  return [entete(fiche), blocIndicateurs(fiche), graphiqueHebdomadaire(fiche),
    element('div', { classe: 'v2-deux' }, [graphiqueMensuel(fiche), tableauDiffusions(fiche)]), pointsAttention(fiche)];
}

export async function pageFicheProduit(zone) {
  const pharmacies = await listePharmacies();
  await pageAvecChoix(zone, (recharger) => barreDeChoix(pharmacies, recharger), contenu);
}
