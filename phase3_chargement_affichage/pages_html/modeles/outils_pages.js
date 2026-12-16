// Outils communs aux 3 pages : lecture des données, création d'éléments, formats français, axes.
// Les textes sont toujours écrits avec textContent : un libellé ne peut jamais devenir du HTML.

"use strict";

// Les chiffres calculés en Python, rangés dans le bloc <script id="donnees" type="application/json">.
const DONNEES = JSON.parse(document.getElementById("donnees").textContent);
const ESPACE_SVG = "http://www.w3.org/2000/svg";

// ---------- Création d'éléments ----------
// Élément HTML : creerElement("td", {classe: "num", texte: "12"}, [enfants])
function creerElement(nom, options = {}, enfants = []) {
  const element = document.createElement(nom);
  if (options.classe) element.className = options.classe;
  if (options.texte !== undefined && options.texte !== null) element.textContent = String(options.texte);
  if (options.couleurDeFond) element.style.background = options.couleurDeFond;
  if (options.attributs) for (const [nomAttribut, valeur] of Object.entries(options.attributs)) element.setAttribute(nomAttribut, valeur);
  for (const enfant of enfants) if (enfant) element.append(enfant);
  return element;
}

// Élément SVG ajouté à son parent : creerSvg(graphique, "rect", {x: 0, y: 0, ...})
function creerSvg(parent, nom, attributs) {
  const element = document.createElementNS(ESPACE_SVG, nom);
  for (const [nomAttribut, valeur] of Object.entries(attributs)) element.setAttribute(nomAttribut, valeur);
  parent.appendChild(element);
  return element;
}

// Texte avec du gras ou de la couleur, sans HTML :
// texteRiche(["Semaine du ", {gras: "3 mars"}, " · ", {texte: "rupture", classe: "neg"}])
function texteRiche(morceaux) {
  const fragment = document.createDocumentFragment();
  for (const morceau of morceaux) {
    if (morceau === null || morceau === undefined || morceau === "") continue;
    if (typeof morceau === "string" || typeof morceau === "number") fragment.append(String(morceau));
    else if (morceau.retourALaLigne) fragment.append(document.createElement("br"));
    else if (morceau.pastille) fragment.append(creerElement("span", {classe: "pastille", couleurDeFond: morceau.pastille}));
    else if (morceau.gras !== undefined) fragment.append(creerElement("b", {classe: morceau.classe, texte: morceau.gras}));
    else fragment.append(creerElement("span", {classe: morceau.classe, texte: morceau.texte}));
  }
  return fragment;
}

// Remplace le contenu d'une zone par un texte riche (bandeau d'information au survol).
function afficherInfo(zone, morceaux) {
  zone.replaceChildren(texteRiche(morceaux));
}

// ---------- Formats français ----------
const dateDuJour = (texteDate) => new Date(texteDate + "T00:00:00");
const jourLong = (texteDate) => dateDuJour(texteDate).toLocaleDateString("fr-FR", {day: "numeric", month: "short", year: "numeric"});
const jourCourt = (texteDate) => dateDuJour(texteDate).toLocaleDateString("fr-FR", {day: "2-digit", month: "2-digit", year: "2-digit"});
const moisCourt = (texteDate) => dateDuJour(texteDate).toLocaleDateString("fr-FR", {month: "short"});
function moisLong(texteMois) {   // "2025-03" -> "Mars 2025"
  const libelle = dateDuJour(texteMois + "-01").toLocaleDateString("fr-FR", {month: "long", year: "numeric"});
  return libelle.charAt(0).toUpperCase() + libelle.slice(1);
}
const estVide = (valeur) => valeur === null || valeur === undefined;
const nombre = (valeur, decimales = 0) => estVide(valeur) ? "—"
  : valeur.toLocaleString("fr-FR", {minimumFractionDigits: decimales, maximumFractionDigits: decimales});
const euros = (valeur) => estVide(valeur) ? "—" : nombre(Math.round(valeur)) + " €";
// Écart en % avec son signe : +12 %, −5 %
const ecart = (pourcent, decimales = 0) => estVide(pourcent) ? "—"
  : (pourcent >= 0 ? "+" : "−") + nombre(Math.abs(pourcent), decimales) + " %";
// Valeur avec son signe et une unité : +1 200 €
const avecSigne = (valeur, unite = "", decimales = 0) => estVide(valeur) ? "—"
  : (valeur >= 0 ? "+" : "−") + nombre(Math.abs(valeur), decimales) + unite;
// Classe CSS d'un écart : vert si positif, rouge si négatif
const classeEcart = (valeur) => estVide(valeur) ? "" : valeur >= 0 ? "positif" : "negatif";
const pluriel = (quantite, mot) => `${nombre(quantite)} ${mot}${quantite > 1 ? "s" : ""}`;
const semainesProduit = (quantite) => `${nombre(quantite)} ${quantite > 1 ? "semaines-produits" : "semaine-produit"}`;

// Nom du mois sous l'axe, seulement s'il reste au moins 30 px depuis le précédent (évite « déc.janv. »).
function etiquetteDeMois(graphique, position, hauteurTotale, texte, dernierePosition) {
  if (position - dernierePosition < 30) return dernierePosition;
  creerSvg(graphique, "text", {x: position, y: hauteurTotale - 10, "text-anchor": "middle", "font-size": 11.5,
    fill: "var(--gris)"}).textContent = texte;
  return position;
}

// ---------- Axes des graphiques ----------
// Pas de graduation « rond » pour avoir au plus 5 graduations.
function graduation(maximum) {
  const pasPossibles = [1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000, 20000, 25000, 50000];
  const pas = pasPossibles.find((valeur) => maximum / valeur <= 5) || 100000;
  return {pas, maximum: Math.ceil(maximum / pas) * pas || pas};
}

// Lignes horizontales et valeurs de l'axe vertical.
function grilleHorizontale(graphique, axe, positionVerticale, gauche, droite, formatValeur = nombre) {
  for (let valeur = 0; valeur <= axe.maximum; valeur += axe.pas) {
    creerSvg(graphique, "line", {x1: gauche, x2: droite, y1: positionVerticale(valeur), y2: positionVerticale(valeur), stroke: "var(--grille)"});
    creerSvg(graphique, "text", {x: gauche - 8, y: positionVerticale(valeur) + 4, "text-anchor": "end", "font-size": 11,
      fill: "var(--gris)"}).textContent = formatValeur(valeur);
  }
}

// En-tête commun : nom de la pharmacie (déjà écrit par Python), titre et sous-titre.
function ecrireEntete(titre, sousTitre) {
  document.getElementById("titre").textContent = titre;
  document.getElementById("identite").textContent = sousTitre;
}

// Cartes d'indicateurs : [{libelle, valeur: [morceaux], detail: [morceaux]}]
function ecrireIndicateurs(zone, cartes) {
  zone.replaceChildren(...cartes.map((carte) => creerElement("div", {classe: "indicateur"}, [
    creerElement("div", {classe: "libelle", texte: carte.libelle}),
    creerElement("div", {classe: "valeur"}, [texteRiche(carte.valeur)]),
    creerElement("div", {classe: "detail"}, [texteRiche(carte.detail)]),
  ])));
}

// Ligne de tableau : chaque cellule est {texte | morceaux, classe}
function ligneDeTableau(cellules) {
  return creerElement("tr", {}, cellules.map((cellule) => {
    const td = creerElement("td", {classe: cellule.classe});
    td.append(texteRiche(cellule.morceaux || [String(cellule.texte ?? "—")]));
    return td;
  }));
}

// Badges « rupture », « vitrine »… : [{texte, classe}]
function badges(liste) {
  const presents = liste.filter((badge) => badge.afficher);
  if (!presents.length) return ["—"];
  return presents.map((badge) => ({texte: badge.texte, classe: "badge " + badge.classe}));
}

// Points d'attention : chaque point est une liste de morceaux.
function ecrirePoints(zone, points) {
  zone.replaceChildren(...points.map((morceaux) => creerElement("li", {}, [texteRiche(morceaux)])));
}
