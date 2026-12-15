// Page « Prévision des ventes » : le résultat de predic_ventes.py de la V2, calculé en phase 2.
// Qualité du modèle face aux méthodes simples, erreur par catégorie, demande prévue des 4 prochaines semaines.

import { lire } from './api.js';
import { element } from './elements.js';
import {
  carte, choix, choixPharmacie, indicateurs, jourLong, listePharmacies, nombre, pageAvecChoix, signe, tableauV2, texteRiche,
} from './v2_outils.js';

const MODELE = 'modèle';
let recherche = '';

function barreDeChoix(pharmacies, recharger) {
  const champ = element('input', { attributs: { type: 'search', placeholder: 'Filtrer les produits (code ou libellé)',
    'aria-label': 'Filtrer les produits', value: recherche } });
  let attente = null;
  champ.addEventListener('input', () => {
    clearTimeout(attente);
    attente = setTimeout(() => { recherche = champ.value.trim(); recharger(); }, 400);
  });
  return carte([element('div', { classe: 'v2-choix' }, [choixPharmacie(pharmacies, recharger),
    element('div', { classe: 'v2-recherche' }, [champ])])]);
}

/** Erreur (WAPE) de chaque méthode par horizon : la plus mauvaise en haut, comme dans la V2. */
function tableauQualite(prevision) {
  const parMethode = {};
  for (const ligne of prevision.evaluation) {
    parMethode[ligne.methode] ??= { methode: ligne.methode };
    parMethode[ligne.methode][ligne.horizon] = ligne;
  }
  const lignes = Object.values(parMethode).sort((premiere, seconde) => seconde.tous.wapePourcent - premiere.tous.wapePourcent);
  const colonnes = [{ titre: 'Méthode', valeur: (ligne) => (ligne.methode === MODELE ? [{ gras: ligne.methode }] : ligne.methode) }];
  for (const horizon of ['1', '2', '3', '4']) {
    colonnes.push({ titre: `S+${horizon}`, nombre: true, valeur: (ligne) => `${nombre(ligne[horizon]?.wapePourcent, 1)} %` });
  }
  colonnes.push({ titre: 'Tous', nombre: true, valeur: (ligne) => [{ gras: `${nombre(ligne.tous.wapePourcent, 1)} %` }] });
  colonnes.push({ titre: 'Erreur moyenne', nombre: true, valeur: (ligne) => `${nombre(ligne.tous.mae, 2)} unité` });
  colonnes.push({ titre: 'Biais', nombre: true, valeur: (ligne) => signe(ligne.tous.biaisPourcent, ' %', 1) });
  return { lignes, tableau: tableauV2(colonnes, lignes) };
}

function blocQualite(prevision) {
  const { lignes, tableau } = tableauQualite(prevision);
  const modele = lignes.find((ligne) => ligne.methode === MODELE);
  const meilleureSimple = Math.min(...lignes.filter((ligne) => ligne.methode !== MODELE).map((ligne) => ligne.tous.wapePourcent));
  const gain = (1 - modele.tous.wapePourcent / meilleureSimple) * 100;
  const test = prevision.evaluation[0];
  return [
    indicateurs([
      { libelle: 'Erreur du modèle (WAPE)', valeur: [`${nombre(modele.tous.wapePourcent, 1)} %`], detail: ['erreur totale / ventes totales, tous horizons'] },
      { libelle: 'Gain sur la meilleure méthode simple', valeur: [{ texte: signe(gain, ' %'), classe: gain >= 0 ? 'positif' : 'negatif' }],
        detail: [`meilleure méthode simple : ${nombre(meilleureSimple, 1)} %`] },
      { libelle: 'Biais du modèle', valeur: [signe(modele.tous.biaisPourcent, ' %', 1)], detail: ['> 0 : surestime · < 0 : sous-estime'] },
      { libelle: 'Période de test', valeur: [`${prevision.evaluation.length ? 26 : 0} sem.`],
        detail: [`du ${jourLong(test.debutTest)} au ${jourLong(test.finTest)}, jamais vue par le modèle`] },
    ]),
    carte([
      element('h3', { texte: 'Qualité des prévisions sur la période de test' }),
      element('div', { classe: 'sous-titre', texte: 'WAPE = erreur totale / volume total, par horizon (S+1 = la semaine suivante). Plus c’est bas, mieux c’est.' }),
      tableau,
      element('p', { classe: 'v2-note' }, texteRiche([
        'Un modèle ne vaut quelque chose que s’il fait mieux que des règles simples : ',
        { gras: 'naïf' }, ' = la dernière semaine connue ; ', { gras: 'moyenne 4 semaines' }, ' = la moyenne des 4 dernières semaines ; ',
        { gras: 'naïf saisonnier recalé' }, ' = l’an dernier × la tendance (la référence sans mise en avant).'])),
    ]),
  ];
}

function blocCategories(prevision) {
  return carte([
    element('h3', { texte: 'Erreur du modèle par catégorie' }),
    element('div', { classe: 'sous-titre', texte: 'Tous horizons, sur la période de test' }),
    tableauV2([
      { titre: 'Catégorie', valeur: (ligne) => ligne.categorie },
      { titre: 'WAPE', nombre: true, valeur: (ligne) => `${nombre(ligne.wapePourcent, 1)} %` },
      { titre: 'Erreur moyenne', nombre: true, valeur: (ligne) => `${nombre(ligne.mae, 2)} unité` },
      { titre: 'Biais', nombre: true, valeur: (ligne) => signe(ligne.biaisPourcent, ' %', 1) },
    ], prevision.categories),
  ]);
}

function blocPrevisions(prevision) {
  const totaux = prevision.totaux;
  return carte([
    element('h3', { texte: 'Demande prévue des 4 prochaines semaines' }),
    element('div', { classe: 'sous-titre', texte: 'Le modèle est ré-entraîné sur tout l’historique, puis part de la dernière semaine connue. '
      + 'Les mises en avant à venir ne sont pas connues : supposées absentes.' }),
    indicateurs(totaux.map((ligne) => ({ libelle: `Semaine du ${jourLong(ligne.semaineCible)}`, valeur: [`${nombre(ligne.demandePrevue)} unités`],
      detail: [`S+${ligne.horizon}, tous produits`] }))),
    tableauV2([
      { titre: 'Produit', valeur: (ligne) => [{ gras: ligne.codeProduit }, ` ${ligne.libelle}`, { retour: true }, { texte: ligne.categorie, classe: 'sous-titre' }] },
      { titre: 'Dernière semaine', nombre: true, valeur: (ligne) => nombre(ligne.demandeDerniereSemaine, 0) },
      { titre: 'Moyenne 4 sem.', nombre: true, valeur: (ligne) => nombre(ligne.moyenne4Semaines, 1) },
      ...[0, 1, 2, 3].map((rang) => ({ titre: `S+${rang + 1}`, nombre: true, valeur: (ligne) => nombre(ligne.demandeParSemaine[rang], 1) })),
      { titre: 'Total 4 sem.', nombre: true, valeur: (ligne) => [{ gras: nombre(ligne.demandePrevue4Semaines, 1) }] },
    ], prevision.produits, 'Aucun produit trouvé.'),
    element('p', { classe: 'v2-note', texte: `${prevision.produits.length} produits affichés, les plus demandés d’abord.` }),
  ]);
}

async function contenu() {
  const prevision = await lire('/analyses-v2/prevision', { pharmacie: choix.pharmacie, texte: recherche, nombre: 50 });
  if (!prevision.evaluation.length) {
    return [carte([element('p', { texte: 'Pas de prévision pour cette pharmacie : il faut au moins 86 semaines de données '
      + '(56 semaines d’historique, 26 semaines de test et 4 semaines à prévoir). Construis plus de données en phase 0 (option --debut).' })])];
  }
  return [...blocQualite(prevision), element('div', { classe: 'v2-deux' }, [blocCategories(prevision), carte([
    element('h3', { texte: 'Variables utilisées par le modèle' }),
    element('ul', { classe: 'v2-attention' }, [
      'demande des 4 dernières semaines, moyennes sur 4, 12 et 52 semaines',
      'demande autour de la semaine cible l’an dernier, tendance sur un an',
      'mise en avant (tête de gondole ou vitrine) la semaine d’origine et la semaine cible',
      'n° de semaine et mois de la cible, catégorie et prix du produit',
    ].map((texte) => element('li', { texte }))),
    element('p', { classe: 'v2-note', texte: 'Modèle : gradient boosting d’arbres (scikit-learn), perte « poisson » adaptée aux comptages. '
      + 'Un modèle par pharmacie. Règle anti-fuite : aucune variable n’utilise une semaine après l’origine (vérifié par test).' }),
  ])]), blocPrevisions(prevision)];
}

export async function pagePrevision(zone) {
  const pharmacies = await listePharmacies();
  await pageAvecChoix(zone, (recharger) => barreDeChoix(pharmacies, recharger), contenu);
}
