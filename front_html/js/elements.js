// Fabrication des éléments de la page.
//
// Règle de sécurité : tout texte (surtout s'il vient des données) est posé avec textContent,
// jamais comme du HTML. Une valeur comme « <img onerror=...> » s'affiche donc telle quelle, sans s'exécuter.

/**
 * Crée un élément HTML.
 * options : { classe, texte, titre, attributs: {...} } ; enfants : éléments ou textes.
 */
export function element(balise, options = {}, enfants = []) {
  const nouvel = document.createElement(balise);
  if (options.classe) nouvel.className = options.classe;
  if (options.texte !== undefined) nouvel.textContent = String(options.texte);
  if (options.titre) nouvel.title = options.titre;
  for (const [nom, valeur] of Object.entries(options.attributs ?? {})) {
    nouvel.setAttribute(nom, valeur);
  }
  for (const enfant of enfants) {
    nouvel.append(enfant);
  }
  return nouvel;
}

/** Crée un élément SVG (graphiques). */
export function elementSvg(balise, attributs = {}, texte) {
  const nouvel = document.createElementNS('http://www.w3.org/2000/svg', balise);
  for (const [nom, valeur] of Object.entries(attributs)) {
    nouvel.setAttribute(nom, valeur);
  }
  if (texte !== undefined) nouvel.textContent = String(texte);
  return nouvel;
}

/** Tableau HTML : colonnes = [{ titre, valeur: (ligne) => texte }]. */
export function tableau(colonnes, lignes) {
  const entete = element('tr', {}, colonnes.map((colonne) => element('th', { texte: colonne.titre })));
  const corps = lignes.map((ligne) =>
    element('tr', {}, colonnes.map((colonne) => element('td', { texte: colonne.valeur(ligne) }))));
  if (!lignes.length) {
    corps.push(element('tr', {}, [element('td', { texte: 'Aucune donnée.', attributs: { colspan: colonnes.length } })]));
  }
  return element('table', {}, [element('thead', {}, [entete]), element('tbody', {}, corps)]);
}

/** Bloc repliable « Voir les données » contenant un tableau. */
export function voirLesDonnees(colonnes, lignes) {
  return element('details', {}, [element('summary', { texte: 'Voir les données' }), tableau(colonnes, lignes)]);
}

/** Carte avec un titre et un grand chiffre. */
export function carte(titre, valeur, aide = '') {
  return element('div', { classe: 'carte', titre: aide }, [
    element('span', { classe: 'carte-titre', texte: titre }),
    element('strong', { classe: 'carte-valeur', texte: valeur }),
  ]);
}

/** Message d'erreur visible. */
export function messageErreur(erreur) {
  return element('p', { classe: 'erreur', texte: erreur.message, attributs: { role: 'alert' } });
}
