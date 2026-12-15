// Point d'entrée : connexion, menu, filtres, affichage de la page choisie.

import { effacerCle, enregistrerCle, lire, lireCle } from './api.js';
import { element, messageErreur } from './elements.js';
import { nomDuMois } from './format.js';
import {
  pageAchatsStock, pageMisesEnAvant, pageProduits, pageQualite, pageSaisonnalite, pageVueEnsemble,
} from './pages.js';
import { pageFicheEmplacement } from './page_v2_fiche_emplacement.js';
import { pageFicheProduit } from './page_v2_fiche_produit.js';
import { pageParc } from './page_v2_parc.js';
import { pagePrevision } from './page_v2_prevision.js';
import { pageRisques, pageTuile } from './page_v2_risques.js';

// Adresse (#...) -> titre, fonction d'affichage, et si la page utilise les filtres.
const PAGES = {
  'vue-ensemble': { titre: "Vue d'ensemble", afficher: pageVueEnsemble, avecFiltres: true },
  produits: { titre: 'Produits (ABC)', afficher: pageProduits, avecFiltres: false },
  saisonnalite: { titre: 'Saisonnalité', afficher: pageSaisonnalite, avecFiltres: false },
  'mises-en-avant': { titre: 'Têtes de gondole', afficher: pageMisesEnAvant, avecFiltres: false },
  'achats-stock': { titre: 'Achats et stock', afficher: pageAchatsStock, avecFiltres: true },
  qualite: { titre: 'Qualité et phases', afficher: pageQualite, avecFiltres: false },
  // Pages reprises de la V2 (calculs en phase 2, design de la V2).
  'fiche-produit': { titre: 'Fiche produit', afficher: pageFicheProduit, avecFiltres: false, groupe: 'Analyses V2' },
  'fiche-emplacement': { titre: 'Fiche emplacement', afficher: pageFicheEmplacement, avecFiltres: false },
  parc: { titre: 'Parc de mises en avant', afficher: pageParc, avecFiltres: false },
  prevision: { titre: 'Prévision des ventes', afficher: pagePrevision, avecFiltres: false },
  'risques-rupture': { titre: 'Risque de rupture', afficher: pageRisques, avecFiltres: false },
  tuile: { titre: 'Tuile produits à risque', afficher: pageTuile, avecFiltres: false },
};

// Filtres partagés par les pages. Liste vide = toutes les pharmacies réelles ; mois vides = toute la période.
const filtres = { pharmacies: [], moisDebut: '', moisFin: '' };
let listesPourFiltres = null;     // pharmacies et mois, lus une seule fois
// True si l'API tourne en local sans clé (python -m api.lancer_api --sans-cle) : pas d'écran de connexion.
let modeSansCle = false;

const menu = document.getElementById('menu');
const contenu = document.getElementById('contenu');

// ---------------------------------------------------------------------------
// Connexion
// ---------------------------------------------------------------------------
function afficherConnexion(message = '') {
  menu.replaceChildren();
  const champCle = element('input', { attributs: {
    type: 'password', name: 'cle', autocomplete: 'off', required: '', minlength: '16', 'aria-label': 'Clé API' } });
  const bouton = element('button', { texte: 'Se connecter', attributs: { type: 'submit' } });
  const zoneMessage = element('div');
  if (message) zoneMessage.append(element('p', { classe: 'erreur', texte: message }));
  const formulaire = element('form', { classe: 'connexion' }, [
    element('label', { texte: 'Clé API ' }, [champCle]), bouton]);

  formulaire.addEventListener('submit', async (evenement) => {
    evenement.preventDefault();
    const cle = champCle.value.trim();
    bouton.disabled = true;
    zoneMessage.replaceChildren();
    try {
      // On essaie la clé sur une route de lecture avant de la garder.
      await lire('/etat', {}, cle);
      enregistrerCle(cle);
      window.location.hash = '#vue-ensemble';
      demarrer();
    } catch (erreur) {
      zoneMessage.replaceChildren(element('p', { classe: 'erreur',
        texte: erreur.statut === 401 ? "Clé refusée par l'API." : erreur.message }));
      bouton.disabled = false;
    }
  });

  contenu.replaceChildren(
    element('h1', { texte: "Connexion à l'API" }),
    element('p', { texte: 'Colle ta clé API (voir api/README.md, section « Les clés API, pas à pas »). '
                          + 'Une clé de lecture suffit.' }),
    formulaire, zoneMessage,
    element('p', { classe: 'note', texte: "La clé reste dans cet onglet du navigateur et disparaît quand on le ferme." }),
  );
  champCle.focus();
}

// ---------------------------------------------------------------------------
// Menu et filtres
// ---------------------------------------------------------------------------
function afficherMenu(pageActive) {
  // Un titre de groupe (par exemple « Analyses V2 ») s'affiche avant la première page du groupe.
  const liens = Object.entries(PAGES).flatMap(([adresse, page]) => [
    ...(page.groupe ? [element('p', { classe: 'groupe-menu', texte: page.groupe })] : []),
    element('a', { texte: page.titre, classe: adresse === pageActive ? 'actif' : '', attributs: { href: `#${adresse}` } })]);
  if (modeSansCle) {
    menu.replaceChildren(...liens, element('p', { classe: 'note', texte: 'Mode local, sans clé.' }));
    return;
  }
  const deconnexion = element('button', { texte: 'Se déconnecter', attributs: { type: 'button' } });
  deconnexion.addEventListener('click', () => { effacerCle(); afficherConnexion(); });
  menu.replaceChildren(...liens, deconnexion);
}

async function blocFiltres() {
  if (!listesPourFiltres) {
    const [pharmacies, mensuelles] = await Promise.all([lire('/pharmacies'), lire('/ventes/mensuelles')]);
    listesPourFiltres = {
      pharmacies: pharmacies.filter((pharmacie) => !pharmacie.estPharmacieTest),
      mois: mensuelles.map((ligne) => ligne.mois),
    };
  }
  const listeMois = (valeurParDefaut, choisi) => {
    const liste = element('select', {}, [element('option', { texte: valeurParDefaut, attributs: { value: '' } }),
      ...listesPourFiltres.mois.map((mois) => element('option', { texte: nomDuMois(mois), attributs: { value: mois } }))]);
    liste.value = choisi;
    return liste;
  };
  const debut = listeMois('début', filtres.moisDebut);
  const fin = listeMois('fin', filtres.moisFin);
  debut.addEventListener('change', () => { filtres.moisDebut = debut.value; afficherPage(); });
  fin.addEventListener('change', () => { filtres.moisFin = fin.value; afficherPage(); });

  const cases = listesPourFiltres.pharmacies.map((pharmacie) => {
    const caseACocher = element('input', { attributs: { type: 'checkbox', value: pharmacie.codePharmacie } });
    caseACocher.checked = filtres.pharmacies.includes(pharmacie.codePharmacie);
    caseACocher.addEventListener('change', () => {
      filtres.pharmacies = caseACocher.checked
        ? [...filtres.pharmacies, pharmacie.codePharmacie]
        : filtres.pharmacies.filter((code) => code !== pharmacie.codePharmacie);
      afficherPage();
    });
    return element('label', {}, [caseACocher, ` ${pharmacie.codePharmacie} — ${pharmacie.ville}`]);
  });
  const resumePharmacies = filtres.pharmacies.length ? `${filtres.pharmacies.length} choisie(s)` : 'toutes';
  const toutAfficher = element('button', { texte: 'Tout afficher', attributs: { type: 'button' } });
  toutAfficher.addEventListener('click', () => {
    filtres.pharmacies = []; filtres.moisDebut = ''; filtres.moisFin = ''; afficherPage(); });

  return element('fieldset', { classe: 'filtres' }, [
    element('legend', { texte: 'Filtres' }),
    element('label', { texte: 'Du ' }, [debut]),
    element('label', { texte: 'au ' }, [fin]),
    element('details', {}, [element('summary', { texte: `Pharmacies : ${resumePharmacies}` }),
      element('div', { classe: 'liste-pharmacies' }, cases)]),
    toutAfficher,
  ]);
}

// ---------------------------------------------------------------------------
// Affichage d'une page
// ---------------------------------------------------------------------------
async function afficherPage() {
  const adresse = window.location.hash.slice(1);
  const nomPage = adresse in PAGES ? adresse : 'vue-ensemble';
  const page = PAGES[nomPage];
  afficherMenu(nomPage);
  document.title = `${page.titre} — dynproject3`;
  const zone = element('div');
  contenu.replaceChildren(element('h1', { texte: page.titre }), element('p', { classe: 'chargement', texte: 'Chargement…' }));
  try {
    const parties = [element('h1', { texte: page.titre })];
    if (page.avecFiltres) parties.push(await blocFiltres());
    await page.afficher(zone, filtres);
    contenu.replaceChildren(...parties, zone);
  } catch (erreur) {
    contenu.replaceChildren(element('h1', { texte: page.titre }), messageErreur(erreur));
  }
}

async function demarrer() {
  // L'API dit si une clé est nécessaire (route /sante, lisible sans clé).
  try {
    const sante = await lire('/sante', {}, null);
    modeSansCle = sante.cleObligatoire === false;
  } catch (erreur) {
    contenu.replaceChildren(element('h1', { texte: 'dynproject3' }), messageErreur(erreur));
    return;
  }
  if (modeSansCle || lireCle()) {
    afficherPage();
  } else {
    afficherConnexion();
  }
}

// L'API a refusé la clé (401) : retour à la connexion.
window.addEventListener('cle-refusee', () => afficherConnexion("Clé refusée par l'API : reconnecte-toi."));
window.addEventListener('hashchange', () => { if (modeSansCle || lireCle()) afficherPage(); });
demarrer();
