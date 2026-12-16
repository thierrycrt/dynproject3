// Page 5 : prévision des ventes des 4 semaines à venir (V2 : predic_ventes.py).
// La prévision est calculée en phase 2 (un modèle par pharmacie) ; la page la montre produit par produit.

const PREVISION = DONNEES.prevision;
const PRODUITS = PREVISION.produits;
const SEMAINES_PASSEES = PREVISION.semaines_passees;
const SEMAINES_PREVUES = PREVISION.semaines_prevues;
const MODELE = DONNEES.methode_modele;
const TOUS = "";                                   // valeur du choix « tous les produits »
const filtres = {texte: "", categorie: "", avecManque: false, nombre: 50};
let produitAffiche = TOUS;

// ---------- En-tête ----------
ecrireEntete("Prévision des ventes des 4 semaines à venir",
  `Du ${jourLong(SEMAINES_PREVUES[0])} au ${jourLong(SEMAINES_PREVUES[SEMAINES_PREVUES.length - 1])} · `
  + `${pluriel(PRODUITS.length, "produit")} · dernière semaine connue : ${jourLong(SEMAINES_PASSEES[SEMAINES_PASSEES.length - 1])}`);

// ---------- Qualité du modèle (évaluation de la phase 2) ----------
// Une ligne par méthode, une colonne par horizon (« 1 » à « 4 ») plus « tous ».
const parMethode = {};
for (const ligne of PREVISION.evaluation) {
  parMethode[ligne.methode] ??= {methode: ligne.methode};
  parMethode[ligne.methode][ligne.horizon] = ligne;
}
const methodes = Object.values(parMethode).sort((premiere, seconde) => seconde.tous.wape_pourcent - premiere.tous.wape_pourcent);
const modele = parMethode[MODELE];
const meilleureSimple = Math.min(...methodes.filter((ligne) => ligne.methode !== MODELE).map((ligne) => ligne.tous.wape_pourcent));
const gainSurLesMethodesSimples = (1 - modele.tous.wape_pourcent / meilleureSimple) * 100;

// ---------- Indicateurs ----------
const totalParSemaine = SEMAINES_PREVUES.map((_, rang) => PRODUITS.reduce((somme, produit) => somme + (produit.demande_prevue[rang] ?? 0), 0));
const produitsAvecManque = PRODUITS.filter((produit) => produit.manque_estime > 0);
ecrireIndicateurs(document.getElementById("indicateurs"), [
  ...SEMAINES_PREVUES.map((semaine, rang) => ({libelle: `S+${rang + 1} · semaine du ${jourLong(semaine)}`,
    valeur: [`${nombre(totalParSemaine[rang])} unités`], detail: ["demande prévue, tous produits"]})),
  {libelle: "Produits avec un manque", valeur: [{texte: nombre(produitsAvecManque.length), classe: produitsAvecManque.length ? "negatif" : ""}],
   detail: ["stock + en-cours < demande prévue sur 4 semaines"]},
  {libelle: "Erreur du modèle (WAPE)", valeur: [`${nombre(modele.tous.wape_pourcent, 1)} %`],
   detail: gainSurLesMethodesSimples >= 0
     ? [{texte: `${nombre(gainSurLesMethodesSimples, 1)} % d'erreur en moins`, classe: "positif"}, " que la meilleure méthode simple"]
     : [{texte: `${nombre(-gainSurLesMethodesSimples, 1)} % d'erreur en plus`, classe: "negatif"}, " que la meilleure méthode simple"]},
]);

// ---------- Graphique : 12 semaines passées + 4 semaines prévues ----------
function seriesDuGraphique() {
  if (produitAffiche === TOUS) {
    return {titre: "Tous les produits",
      passe: SEMAINES_PASSEES.map((_, rang) => PRODUITS.reduce((somme, produit) => somme + produit.demande_passee[rang], 0)),
      prevu: totalParSemaine};
  }
  const produit = PRODUITS.find((ligne) => ligne.code_produit === produitAffiche);
  return {titre: `${produit.code_produit} · ${produit.libelle}`, passe: produit.demande_passee, prevu: produit.demande_prevue, produit};
}

function dessinerGraphique() {
  const series = seriesDuGraphique();
  document.getElementById("titre-graphique").textContent = `Demande des ${SEMAINES_PASSEES.length} dernières semaines et des 4 semaines prévues — ${series.titre}`;
  const graphique = document.getElementById("graphique");
  graphique.replaceChildren();
  const largeurTotale = 1150, hauteurTotale = 340;
  const marge = {haut: 24, droite: 8, bas: 30, gauche: 48};
  const semaines = [...SEMAINES_PASSEES.map((semaine, rang) => ({semaine, valeur: series.passe[rang], prevue: false, rang})),
    ...SEMAINES_PREVUES.map((semaine, rang) => ({semaine, valeur: series.prevu[rang] ?? 0, prevue: true, rang}))];
  const largeurUtile = largeurTotale - marge.gauche - marge.droite, hauteurUtile = hauteurTotale - marge.haut - marge.bas;
  const pas = largeurUtile / semaines.length, largeurBarre = pas * 0.7;
  const axe = graduation(Math.max(1, ...semaines.map((semaine) => semaine.valeur)));
  const positionVerticale = (valeur) => marge.haut + hauteurUtile * (1 - valeur / axe.maximum);
  grilleHorizontale(graphique, axe, positionVerticale, marge.gauche, largeurTotale - marge.droite);

  // Motif hachuré des semaines prévues (défini dans le SVG, sans fichier extérieur).
  const definitions = creerSvg(graphique, "defs", {});
  const motif = creerSvg(definitions, "pattern", {id: "motif-prevu", width: 6, height: 6, patternUnits: "userSpaceOnUse",
    patternTransform: "rotate(45)"});
  creerSvg(motif, "rect", {width: 6, height: 6, fill: "var(--prevu)", "fill-opacity": 0.25});
  creerSvg(motif, "rect", {width: 3, height: 6, fill: "var(--prevu)"});

  // Séparation entre le passé et la prévision.
  const debutPrevision = marge.gauche + SEMAINES_PASSEES.length * pas;
  creerSvg(graphique, "line", {x1: debutPrevision, x2: debutPrevision, y1: marge.haut - 14, y2: marge.haut + hauteurUtile,
    stroke: "var(--gris)", "stroke-dasharray": "4 3"});
  creerSvg(graphique, "text", {x: debutPrevision + 6, y: marge.haut - 6, "font-size": 11.5, fill: "var(--gris)"}).textContent = "prévision →";

  const zoneInfo = document.getElementById("info-graphique");
  let cadreSelection = null;
  semaines.forEach((semaine, position) => {
    const gauche = marge.gauche + position * pas + (pas - largeurBarre) / 2;
    creerSvg(graphique, "rect", {x: gauche, y: positionVerticale(semaine.valeur), width: largeurBarre,
      height: Math.max(0, positionVerticale(0) - positionVerticale(semaine.valeur)),
      fill: semaine.prevue ? "url(#motif-prevu)" : "var(--passe)", stroke: semaine.prevue ? "var(--prevu)" : "none", rx: 2});
    creerSvg(graphique, "text", {x: gauche + largeurBarre / 2, y: positionVerticale(semaine.valeur) - 5, "text-anchor": "middle",
      "font-size": 10.5, fill: semaine.prevue ? "var(--prevu)" : "var(--gris)", "font-weight": semaine.prevue ? 700 : 400})
      .textContent = nombre(semaine.valeur, series.produit && semaine.prevue ? 1 : 0);
    creerSvg(graphique, "text", {x: gauche + largeurBarre / 2, y: hauteurTotale - 10, "text-anchor": "middle", "font-size": 10.5,
      fill: "var(--gris)"}).textContent = semaine.prevue ? `S+${semaine.rang + 1}` : jourCourt(semaine.semaine).slice(0, 5);
    const zoneSurvol = creerSvg(graphique, "rect", {x: marge.gauche + position * pas, y: marge.haut, width: pas, height: hauteurUtile,
      fill: "transparent"});
    zoneSurvol.addEventListener("mouseenter", () => {
      if (cadreSelection) cadreSelection.remove();
      cadreSelection = creerSvg(graphique, "rect", {x: gauche - 2, y: marge.haut, width: largeurBarre + 4, height: hauteurUtile,
        fill: "#1f2430", "fill-opacity": 0.05, "pointer-events": "none"});
      afficherInfo(zoneInfo, [{gras: `Semaine du ${jourLong(semaine.semaine)}`}, " · ",
        semaine.prevue ? `demande prévue (S+${semaine.rang + 1}) : ${nombre(semaine.valeur, 1)} unités`
          : `demande constatée : ${pluriel(semaine.valeur, "unité")}`]);
    });
  });
  // Moyenne des 4 dernières semaines connues : repère pour juger la prévision.
  const moyenneRecente = series.passe.slice(-4).reduce((somme, valeur) => somme + valeur, 0) / 4;
  creerSvg(graphique, "line", {x1: marge.gauche, x2: largeurTotale - marge.droite, y1: positionVerticale(moyenneRecente),
    y2: positionVerticale(moyenneRecente), stroke: "var(--reference)", "stroke-width": 2, "stroke-dasharray": "3 3", "pointer-events": "none"});
  creerSvg(graphique, "line", {x1: marge.gauche, x2: largeurTotale - marge.droite, y1: positionVerticale(0), y2: positionVerticale(0),
    stroke: "#c9ccd3"});
  if (series.produit) {
    const produit = series.produit;
    afficherInfo(zoneInfo, [{gras: produit.libelle}, ` · ${produit.categorie} · prévu sur 4 semaines : `,
      {gras: `${nombre(produit.demande_prevue_4_semaines, 1)} unités`}, ` · stock ${nombre(produit.stock_fin)} · en-cours ${nombre(produit.en_cours_fournisseur)}`,
      produit.manque_estime ? " · " : "", produit.manque_estime ? {texte: `manque estimé ${nombre(produit.manque_estime)}`, classe: "orange"} : ""]);
  }
}

// Liste des produits du graphique : tous, puis chaque produit (le plus demandé d'abord).
const choixProduit = document.getElementById("choix-produit");
choixProduit.replaceChildren(creerElement("option", {texte: "Tous les produits", attributs: {value: TOUS}}),
  ...PRODUITS.map((produit) => creerElement("option", {texte: `${produit.code_produit} · ${produit.libelle}`, attributs: {value: produit.code_produit}})));
choixProduit.addEventListener("change", () => { produitAffiche = choixProduit.value; dessinerGraphique(); dessinerTableau(); });

// ---------- Tableau des produits ----------
const categories = [...new Set(PRODUITS.map((produit) => produit.categorie))].sort((premiere, seconde) => premiere.localeCompare(seconde, "fr"));
const listeCategories = document.getElementById("filtre-categorie");
listeCategories.replaceChildren(creerElement("option", {texte: "toutes", attributs: {value: ""}}),
  ...categories.map((categorie) => creerElement("option", {texte: categorie, attributs: {value: categorie}})));
listeCategories.addEventListener("change", () => { filtres.categorie = listeCategories.value; dessinerTableau(); });
const listeNombre = document.getElementById("filtre-nombre");
listeNombre.replaceChildren(...[[50, "50"], [200, "200"], [100000, "tous"]].map(([valeur, texte]) =>
  creerElement("option", {texte, attributs: {value: valeur}})));
listeNombre.addEventListener("change", () => { filtres.nombre = Number(listeNombre.value); dessinerTableau(); });
const champTexte = document.getElementById("filtre-texte");
champTexte.addEventListener("input", () => { filtres.texte = champTexte.value.trim().toLowerCase(); dessinerTableau(); });
const caseManque = document.getElementById("filtre-manque");
caseManque.addEventListener("change", () => { filtres.avecManque = caseManque.checked; dessinerTableau(); });

document.getElementById("entetes").replaceChildren(...["Produit", "Moyenne 4 sem.",
  ...SEMAINES_PREVUES.map((semaine, rang) => `S+${rang + 1} (${jourCourt(semaine).slice(0, 5)})`), "Total 4 sem.", "Stock", "En-cours", "Manque estimé"]
  .map((titre, rang) => creerElement("th", {classe: rang ? "num" : "", texte: titre})));

function dessinerTableau() {
  const retenus = PRODUITS.filter((produit) => (!filtres.categorie || produit.categorie === filtres.categorie)
    && (!filtres.avecManque || produit.manque_estime > 0)
    && (!filtres.texte || produit.code_produit.toLowerCase().includes(filtres.texte) || produit.libelle.toLowerCase().includes(filtres.texte)));
  const affiches = retenus.slice(0, filtres.nombre);
  const corps = document.getElementById("tableau-produits");
  if (!affiches.length) {
    corps.replaceChildren(creerElement("tr", {}, [creerElement("td", {texte: "Aucun produit trouvé.", classe: "sous-titre", attributs: {colspan: 10}})]));
  } else {
    corps.replaceChildren(...affiches.map((produit) => {
      const ligne = ligneDeTableau([
        {morceaux: [{gras: produit.code_produit}, ` ${produit.libelle}`, {retourALaLigne: true}, {texte: produit.categorie, classe: "sous-titre"}]},
        {texte: nombre(produit.moyenne_4_semaines, 1), classe: "num"},
        ...produit.demande_prevue.map((valeur) => ({texte: nombre(valeur, 1), classe: "num"})),
        {morceaux: [{gras: nombre(produit.demande_prevue_4_semaines, 1)}], classe: "num"},
        {texte: nombre(produit.stock_fin), classe: "num"},
        {texte: nombre(produit.en_cours_fournisseur), classe: "num"},
        {morceaux: produit.manque_estime ? [{texte: nombre(produit.manque_estime), classe: "badge badge-manque"}] : ["—"], classe: "num"},
      ]);
      if (produit.code_produit === produitAffiche) ligne.classList.add("selectionne");
      ligne.addEventListener("click", () => {
        produitAffiche = produit.code_produit;
        choixProduit.value = produitAffiche;
        dessinerGraphique();
        dessinerTableau();
        document.getElementById("titre-graphique").scrollIntoView({behavior: "smooth"});
      });
      return ligne;
    }));
  }
  document.getElementById("note-tableau").textContent =
    `${nombre(affiches.length)} produit${affiches.length > 1 ? "s" : ""} affiché${affiches.length > 1 ? "s" : ""} sur ${nombre(retenus.length)}, les plus demandés d'abord.`;
}

// ---------- Tableaux de qualité ----------
const premiereLigne = PREVISION.evaluation[0];
document.getElementById("periode-test").textContent = `Erreur mesurée du ${jourLong(String(premiereLigne.debut_test).slice(0, 10))} `
  + `au ${jourLong(String(premiereLigne.fin_test).slice(0, 10))}, semaines jamais vues par le modèle. WAPE = erreur totale / volume total.`;
document.getElementById("entetes-qualite").replaceChildren(...["Méthode", "S+1", "S+2", "S+3", "S+4", "Tous", "Biais"]
  .map((titre, rang) => creerElement("th", {classe: rang ? "num" : "", texte: titre})));
document.getElementById("tableau-qualite").replaceChildren(...methodes.map((ligne) => ligneDeTableau([
  {morceaux: [ligne.methode === MODELE ? {gras: ligne.methode} : ligne.methode]},
  ...["1", "2", "3", "4"].map((horizon) => ({texte: `${nombre(ligne[horizon]?.wape_pourcent, 1)} %`, classe: "num"})),
  {morceaux: [{gras: `${nombre(ligne.tous.wape_pourcent, 1)} %`}], classe: "num"},
  {texte: avecSigne(ligne.tous.biais_pourcent, " %", 1), classe: "num"},
])));
document.getElementById("tableau-categories").replaceChildren(...PREVISION.categories.map((ligne) => ligneDeTableau([
  {texte: ligne.categorie},
  {texte: `${nombre(ligne.wape_pourcent, 1)} %`, classe: "num"},
  {texte: `${nombre(ligne.mae, 2)} unité`, classe: "num"},
  {texte: avecSigne(ligne.biais_pourcent, " %", 1), classe: "num"},
])));
ecrirePoints(document.getElementById("explications"), [
  ["Un modèle ne vaut quelque chose que s'il fait mieux que des règles simples : ", {gras: "naïf"}, " = la dernière semaine connue ; ",
    {gras: "moyenne 4 semaines"}, " ; ", {gras: "naïf saisonnier recalé"}, " = l'an dernier × la tendance."],
  [{gras: "Modèle"}, " : gradient boosting d'arbres (scikit-learn, perte « poisson »), un par pharmacie, ré-entraîné sur tout l'historique."],
  ["Les ", {gras: "mises en avant à venir"}, " ne sont pas connues : elles sont supposées absentes."],
  ["Biais > 0 : le modèle surestime ; < 0 : il sous-estime. Sur de petits volumes (moins d'une unité par semaine), l'erreur relative reste forte."],
]);

dessinerGraphique();
dessinerTableau();
