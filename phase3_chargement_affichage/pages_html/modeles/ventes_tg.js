// Page 2 : ventes d'une tête de gondole ou d'une vitrine (V2 : moy_fiche_emplacement.py).
// Tous les produits passés sur l'emplacement : vendu et référence, occupation semaine par semaine, diffusions.

const FICHE = DONNEES.fiche;
const EMPLACEMENT = FICHE.emplacement;
const CHIFFRES = FICHE.indicateurs;
const COULEURS = DONNEES.couleurs;                // couleur de chaque produit (choisie en Python)
const LIBELLES = Object.fromEntries(FICHE.par_produit.map((produit) => [produit.code_produit, produit.libelle]));
const couleurDuProduit = (codeProduit) => COULEURS[codeProduit] || DONNEES.couleur_autres;

// ---------- En-tête ----------
ecrireEntete(`${EMPLACEMENT.code_emplacement} · ${EMPLACEMENT.libelle}`,
  `${EMPLACEMENT.type_emplacement} · ${DONNEES.nombre_semaines} semaines, du ${jourLong(FICHE.debut)} au ${jourLong(FICHE.fin)}`);

// ---------- Indicateurs cumulés ----------
ecrireIndicateurs(document.getElementById("indicateurs"), [
  {libelle: "Produits mis en avant", valeur: [nombre(CHIFFRES.nombre_produits)],
   detail: [`${pluriel(CHIFFRES.nombre_diffusions, "mise")} en avant sur la période`]},
  {libelle: "Occupation", valeur: [`${CHIFFRES.taux_occupation_pourcent} %`],
   detail: [`${CHIFFRES.nombre_semaines_occupees} semaines occupées sur ${DONNEES.nombre_semaines}`
     + (CHIFFRES.produits_maximum_meme_semaine > 1 ? ` · jusqu'à ${CHIFFRES.produits_maximum_meme_semaine} produits la même semaine` : "")]},
  {libelle: "Ventes sur l'emplacement", valeur: [nombre(CHIFFRES.quantite_vendue)],
   detail: [`unités · ${euros(CHIFFRES.montant_ttc)} TTC`]},
  {libelle: "Écart brut", valeur: [{texte: ecart(CHIFFRES.ecart_brut_pourcent), classe: classeEcart(CHIFFRES.ecart_brut_pourcent)}],
   detail: ["vs la moyenne hors mise en avant de chaque produit, saisons mélangées"]},
  {libelle: "Écart vs référence sans mise en avant",
   valeur: [{texte: ecart(CHIFFRES.ecart_reference_pourcent), classe: classeEcart(CHIFFRES.ecart_reference_pourcent)}],
   detail: [(CHIFFRES.gain_estime_unites !== null ? `≈ ${avecSigne(CHIFFRES.gain_estime_unites)} unités · ` : "")
     + "corrigé de la saison" + (CHIFFRES.nombre_semaines_rupture ? ", hors semaines en rupture" : "")]},
  {libelle: "Ruptures pendant la mise en avant", valeur: [nombre(CHIFFRES.nombre_semaines_rupture)],
   detail: [CHIFFRES.nombre_semaines_rupture ? `${CHIFFRES.nombre_semaines_rupture > 1 ? "semaines-produits" : "semaine-produit"} · ${nombre(CHIFFRES.ventes_perdues)} ventes perdues` : "aucune sur la période"]},
]);

// ---------- Graphique par produit : vendu et référence ----------
(function graphiqueDesProduits() {
  const graphique = document.getElementById("graphique-produits");
  const nombreProduits = FICHE.par_produit.length;
  if (!nombreProduits) { graphique.style.display = "none"; return; }
  const largeurTotale = 1150, hauteurTotale = 330;
  const marge = {haut: 34, droite: 8, bas: 46, gauche: 48};
  graphique.setAttribute("viewBox", `0 0 ${largeurTotale} ${hauteurTotale}`);
  const largeurUtile = largeurTotale - marge.gauche - marge.droite;
  const hauteurUtile = hauteurTotale - marge.haut - marge.bas;
  const pas = largeurUtile / nombreProduits;
  const largeurGroupe = Math.min(pas * 0.7, 120), largeurBarre = (largeurGroupe - 2) / 2;   // 2 px entre les deux barres
  const axe = graduation(Math.max(1, ...FICHE.par_produit.map((produit) => Math.max(produit.quantite_vendue, produit.reference))));
  const positionVerticale = (valeur) => marge.haut + hauteurUtile * (1 - valeur / axe.maximum);
  grilleHorizontale(graphique, axe, positionVerticale, marge.gauche, largeurTotale - marge.droite);
  const zoneInfo = document.getElementById("info-produits");
  let cadreSelection = null;

  // Barre aux coins arrondis en haut seulement (le bas est posé sur la ligne zéro).
  function barre(gauche, valeur, couleur) {
    const hauteur = Math.max(0, positionVerticale(0) - positionVerticale(valeur));
    const arrondi = Math.min(4, hauteur / 2, largeurBarre / 2);
    const haut = positionVerticale(valeur), bas = positionVerticale(0), droite = gauche + largeurBarre;
    return creerSvg(graphique, "path", {fill: couleur, d: `M${gauche},${bas} V${haut + arrondi} Q${gauche},${haut} ${gauche + arrondi},${haut} `
      + `H${droite - arrondi} Q${droite},${haut} ${droite},${haut + arrondi} V${bas} Z`});
  }

  FICHE.par_produit.forEach((produit, rang) => {
    const gauche = marge.gauche + rang * pas + (pas - largeurGroupe) / 2;
    barre(gauche, produit.quantite_vendue, couleurDuProduit(produit.code_produit));
    barre(gauche + largeurBarre + 2, produit.reference, "var(--reference-gris)");
    // Étiquette : l'écart, ou « rupture » quand toutes les semaines étaient en rupture (écart non mesurable).
    const etiquette = produit.ecart_reference_pourcent !== null ? ecart(produit.ecart_reference_pourcent)
      : produit.nombre_semaines_rupture ? "rupture" : null;
    // Sans assez de place (plus de 25 produits environ), l'écart reste lisible au survol et dans le tableau.
    if (etiquette && pas >= 45) {
      const largeurEtiquette = etiquette.length * 7 + 12, centre = gauche + largeurGroupe / 2;
      const hautEtiquette = positionVerticale(Math.max(produit.quantite_vendue, produit.reference)) - 24;
      creerSvg(graphique, "rect", {x: centre - largeurEtiquette / 2, y: hautEtiquette, width: largeurEtiquette, height: 18,
        rx: 9, fill: "#fff", stroke: "#d3d7de"});
      creerSvg(graphique, "text", {x: centre, y: hautEtiquette + 12.5, "text-anchor": "middle", "font-size": 11.5, "font-weight": 700,
        fill: (produit.ecart_reference_pourcent ?? -1) >= 0 ? "var(--vert)" : "var(--rouge)"}).textContent = etiquette;
    }
    // Libellé sous la barre s'il y a la place (environ 90 px par produit), sinon le code seul.
    if (pas >= 90) {
      const libelle = produit.libelle.length > 24 ? produit.libelle.slice(0, 23) + "…" : produit.libelle;
      creerSvg(graphique, "text", {x: gauche + largeurGroupe / 2, y: hauteurTotale - 26, "text-anchor": "middle",
        "font-size": 11.5, fill: "var(--texte)"}).textContent = libelle;
    }
    creerSvg(graphique, "text", {x: gauche + largeurGroupe / 2, y: hauteurTotale - 11, "text-anchor": "middle",
      "font-size": pas >= 90 ? 10.5 : 10, fill: "var(--gris)"}).textContent =
      pas >= 60 ? produit.code_produit : produit.code_produit.replace(/^PARA/, "");   // « 0060 » quand la place manque

    const zoneSurvol = creerSvg(graphique, "rect", {x: marge.gauche + rang * pas, y: marge.haut - 28, width: pas,
      height: hauteurUtile + 28, fill: "transparent"});
    zoneSurvol.addEventListener("mouseenter", () => {
      if (cadreSelection) cadreSelection.remove();
      cadreSelection = creerSvg(graphique, "rect", {x: gauche - 4, y: marge.haut - 30, width: largeurGroupe + 8,
        height: hauteurUtile + 30, fill: "none", stroke: "#1f2430", "stroke-width": 1.2, rx: 6, "pointer-events": "none"});
      const morceaux = [{pastille: couleurDuProduit(produit.code_produit)}, {gras: `${produit.code_produit} · ${produit.libelle}`},
        ` · ${pluriel(produit.nombre_diffusions, "mise")} en avant, ${pluriel(produit.nombre_semaines, "semaine")} sur l'emplacement · `
        + `${nombre(produit.quantite_vendue)} unités vendues (${euros(produit.montant_ttc)} TTC) · référence ${nombre(produit.reference, 1)} · écart corrigé `,
        {gras: ecart(produit.ecart_reference_pourcent), classe: classeEcart(produit.ecart_reference_pourcent)},
        {retourALaLigne: true},
        `moyenne hors mise en avant ${nombre(produit.moyenne_hors_diffusion, 1)} / sem. · écart brut `,
        {texte: ecart(produit.ecart_brut_pourcent), classe: classeEcart(produit.ecart_brut_pourcent)}];
      if (produit.nombre_semaines_rupture) {
        morceaux.push(" · ", {texte: `${pluriel(produit.nombre_semaines_rupture, "semaine")} en rupture, `
          + `${nombre(produit.ventes_perdues)} ventes perdues`, classe: "rouge"});
      }
      afficherInfo(zoneInfo, morceaux);
    });
  });
  creerSvg(graphique, "line", {x1: marge.gauche, x2: largeurTotale - marge.droite, y1: positionVerticale(0),
    y2: positionVerticale(0), stroke: "#c9ccd3"});

  document.getElementById("tableau-produits").replaceChildren(...FICHE.par_produit.map((produit) => ligneDeTableau([
    {morceaux: [{pastille: couleurDuProduit(produit.code_produit)}, `${produit.code_produit} · ${produit.libelle}`]},
    {texte: produit.nombre_diffusions, classe: "num"},
    {texte: produit.nombre_semaines, classe: "num"},
    {texte: nombre(produit.quantite_vendue), classe: "num"},
    {texte: euros(produit.montant_ttc), classe: "num"},
    {texte: nombre(produit.reference, 1), classe: "num"},
    {morceaux: [{gras: ecart(produit.ecart_reference_pourcent)}], classe: "num " + classeEcart(produit.ecart_reference_pourcent)},
    {texte: nombre(produit.moyenne_hors_diffusion, 1), classe: "num"},
    {texte: ecart(produit.ecart_brut_pourcent), classe: "num " + classeEcart(produit.ecart_brut_pourcent)},
    {morceaux: badges([{afficher: produit.nombre_semaines_rupture > 0, texte: "rupture", classe: "badge-rupture"}])},
  ])));
})();

// ---------- Occupation semaine par semaine : barres empilées par produit ----------
(function graphiqueDesSemaines() {
  const graphique = document.getElementById("graphique-semaines");
  const largeurTotale = 1150, hauteurTotale = 340;
  const marge = {haut: 12, droite: 8, bas: 30, gauche: 44};
  const largeurUtile = largeurTotale - marge.gauche - marge.droite;
  const hauteurUtile = hauteurTotale - marge.haut - marge.bas;
  const pas = largeurUtile / FICHE.semaines.length, largeurBarre = pas * 0.8;
  const totaux = FICHE.semaines.map((semaine) => semaine.produits.reduce((somme, produit) => somme + produit.quantite_vendue, 0));
  const axe = graduation(Math.max(1, ...totaux, ...FICHE.semaines.map((semaine) => semaine.reference ?? 0)));
  const positionVerticale = (valeur) => marge.haut + hauteurUtile * (1 - valeur / axe.maximum);
  grilleHorizontale(graphique, axe, positionVerticale, marge.gauche, largeurTotale - marge.droite);

  // Légende : les produits en couleur, puis « autres produits » en gris s'il y en a.
  const produitsEnCouleur = FICHE.par_produit.filter((produit) => COULEURS[produit.code_produit] !== DONNEES.couleur_autres);
  const elementsDeLegende = produitsEnCouleur.map((produit) => creerElement("span", {}, [
    creerElement("i", {classe: "carre", couleurDeFond: couleurDuProduit(produit.code_produit)}), produit.libelle]));
  if (produitsEnCouleur.length < FICHE.par_produit.length) {
    elementsDeLegende.push(creerElement("span", {}, [creerElement("i", {classe: "carre", couleurDeFond: DONNEES.couleur_autres}),
      `${FICHE.par_produit.length - produitsEnCouleur.length} autres produits`]));
  }
  elementsDeLegende.push(creerElement("span", {}, [creerElement("i", {classe: "tirets"}), "Référence sans mise en avant"]));
  document.getElementById("legende-semaines").replaceChildren(...elementsDeLegende);

  const zoneInfo = document.getElementById("info-semaines");
  let fondSelection = null, moisPrecedent = null, positionDuDernierMois = -Infinity;
  FICHE.semaines.forEach((semaine, rang) => {
    const gauche = marge.gauche + rang * pas + (pas - largeurBarre) / 2;
    let cumul = 0;
    semaine.produits.forEach((produit, position) => {
      const hauteur = positionVerticale(cumul) - positionVerticale(cumul + produit.quantite_vendue);
      creerSvg(graphique, "rect", {x: gauche, y: positionVerticale(cumul + produit.quantite_vendue), width: largeurBarre,
        height: Math.max(0, hauteur), fill: couleurDuProduit(produit.code_produit), rx: position === semaine.produits.length - 1 ? 2 : 0});
      // 2 px de fond blanc entre deux produits empilés.
      if (position > 0) creerSvg(graphique, "rect", {x: gauche, y: positionVerticale(cumul) - 1, width: largeurBarre, height: 2, fill: "#fff"});
      cumul += produit.quantite_vendue;
    });
    if (semaine.reference !== null) {
      creerSvg(graphique, "line", {x1: gauche - 1, x2: gauche + largeurBarre + 1, y1: positionVerticale(semaine.reference),
        y2: positionVerticale(semaine.reference), stroke: "var(--reference)", "stroke-width": 2, "stroke-dasharray": "3 3",
        "pointer-events": "none"});
    }
    const zoneSurvol = creerSvg(graphique, "rect", {x: marge.gauche + rang * pas, y: marge.haut, width: pas,
      height: hauteurUtile, fill: "transparent"});
    zoneSurvol.addEventListener("mouseenter", () => {
      if (fondSelection) fondSelection.remove();
      fondSelection = creerSvg(graphique, "rect", {x: gauche - 1.5, y: marge.haut, width: largeurBarre + 3, height: hauteurUtile,
        fill: "#1f2430", "fill-opacity": 0.06, "pointer-events": "none"});
      const morceaux = [{gras: `Semaine du ${jourLong(semaine.semaine)}`}, " · "];
      if (!semaine.produits.length) {
        morceaux.push("emplacement libre (aucun produit mis en avant)");
      } else {
        semaine.produits.forEach((produit, position) => {
          if (position > 0) morceaux.push(" · ");
          morceaux.push({pastille: couleurDuProduit(produit.code_produit)},
            `${LIBELLES[produit.code_produit] ?? produit.code_produit} : ${pluriel(produit.quantite_vendue, "unité")}`);
          if (produit.rupture) morceaux.push(" ", {texte: "(rupture)", classe: "rouge"});
        });
        if (semaine.reference !== null) {
          const ecartSemaine = semaine.reference > 0 ? Math.round((totaux[rang] / semaine.reference - 1) * 100) : null;
          morceaux.push(` · référence ≈ ${nombre(semaine.reference, 1)} (${ecart(ecartSemaine)})`);
        }
      }
      afficherInfo(zoneInfo, morceaux);
    });
    const mois = dateDuJour(semaine.semaine).getMonth();
    if (mois !== moisPrecedent) {
      positionDuDernierMois = etiquetteDeMois(graphique, gauche + largeurBarre / 2, hauteurTotale, moisCourt(semaine.semaine),
        positionDuDernierMois);
      moisPrecedent = mois;
    }
  });
  creerSvg(graphique, "line", {x1: marge.gauche, x2: largeurTotale - marge.droite, y1: positionVerticale(0),
    y2: positionVerticale(0), stroke: "#c9ccd3"});
})();

// ---------- Tableau des mises en avant ----------
(function tableauDesDiffusions() {
  const corps = document.getElementById("tableau-diffusions");
  if (!FICHE.diffusions.length) {
    corps.replaceChildren(creerElement("tr", {}, [creerElement("td", {texte: "Aucune mise en avant sur la période.",
      classe: "sous-titre", attributs: {colspan: 6}})]));
    return;
  }
  corps.replaceChildren(...FICHE.diffusions.map((diffusion) => ligneDeTableau([
    {morceaux: [`${jourCourt(diffusion.date_debut)} → ${jourCourt(diffusion.date_fin)}`, {retourALaLigne: true},
      {texte: `${diffusion.nombre_semaines} sem.`, classe: "sous-titre"}]},
    {morceaux: [{pastille: couleurDuProduit(diffusion.code_produit)}, `${diffusion.code_produit} · ${diffusion.libelle}`,
      {retourALaLigne: true}, {texte: diffusion.campagne ?? "sans campagne", classe: "sous-titre"}]},
    {texte: nombre(diffusion.quantite_vendue), classe: "num"},
    {texte: nombre(diffusion.reference, 1), classe: "num"},
    {morceaux: [{gras: ecart(diffusion.ecart_pourcent)}], classe: "num " + classeEcart(diffusion.ecart_pourcent)},
    {morceaux: badges([
      {afficher: diffusion.rupture, texte: "rupture", classe: "badge-rupture"},
      {afficher: diffusion.aussi_ailleurs, texte: "aussi ailleurs", classe: "badge-ailleurs"}])},
  ])));
})();

// ---------- Points d'attention ----------
(function pointsDAttention() {
  const points = [];
  if (!CHIFFRES.nombre_diffusions) points.push(["Aucune mise en avant sur la période : impossible de mesurer l'effet de l'emplacement."]);
  const nombreAilleurs = FICHE.diffusions.filter((diffusion) => diffusion.aussi_ailleurs).length;
  if (nombreAilleurs) {
    points.push([{gras: "Mises en avant simultanées : "}, `${pluriel(nombreAilleurs, "mise")} en avant tombe${nombreAilleurs > 1 ? "nt" : ""} `
      + "la même semaine qu'une mise en avant du même produit sur un autre emplacement. L'effet propre de cet emplacement ne peut pas être isolé."]);
  }
  if (CHIFFRES.produits_maximum_meme_semaine > 1) {
    points.push([{gras: "Emplacement partagé : "}, `jusqu'à ${CHIFFRES.produits_maximum_meme_semaine} produits la même semaine. `
      + "Les produits se partagent l'attention : l'effet d'une mise en avant dépend aussi de ses voisins."]);
  }
  if (CHIFFRES.nombre_semaines_rupture) {
    points.push([{gras: "Ruptures : "}, `${semainesProduit(CHIFFRES.nombre_semaines_rupture)} en rupture pendant une mise en avant `
      + `(${nombre(CHIFFRES.ventes_perdues)} ventes perdues). Elles sont exclues de l'écart corrigé. Vérifier le stock avant de programmer l'emplacement.`]);
  }
  const contraires = FICHE.par_produit.filter((produit) => produit.ecart_brut_pourcent !== null && produit.ecart_reference_pourcent !== null
    && Math.sign(produit.ecart_brut_pourcent) !== Math.sign(produit.ecart_reference_pourcent));
  if (contraires.length) {
    points.push([{gras: "Saisonnalité : "}, `pour ${contraires.map((produit) => produit.libelle).join(", ")}, l'écart brut et l'écart corrigé `
      + "sont de signes opposés. Le produit a été mis en avant hors de sa saison forte (ou en pleine saison) : seul l'écart corrigé tient compte de la période."]);
  }
  points.push([{gras: "Écart brut ou écart corrigé : "}, `l'écart brut (${ecart(CHIFFRES.ecart_brut_pourcent)}) compare chaque produit à sa moyenne `
    + `hors mise en avant sur la période. L'écart corrigé (${ecart(CHIFFRES.ecart_reference_pourcent)}) le compare à la même période `
    + "de l'année précédente, recalée au niveau actuel."]);
  ecrirePoints(document.getElementById("attention"), points);
})();
