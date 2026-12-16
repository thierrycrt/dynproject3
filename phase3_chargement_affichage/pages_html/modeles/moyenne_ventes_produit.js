// Page 1 : moyenne des ventes d'un produit (V2 : moy_ventes_produit.py).
// Ventes par semaine avec les bandes de mise en avant, ventes par mois, tableau des diffusions, points d'attention.

const FICHE = DONNEES.fiche;
const PRODUIT = FICHE.produit;
const CHIFFRES = FICHE.indicateurs;
const NOMBRE_SEMAINES = FICHE.semaines.length;

// ---------- En-tête ----------
ecrireEntete(`${PRODUIT.code_produit} · ${PRODUIT.libelle}`,
  `${PRODUIT.categorie} · ${PRODUIT.marque} · fournisseur ${PRODUIT.code_fournisseur} · ${nombre(PRODUIT.prix_vente_ttc, 2)} € TTC · `
  + `${NOMBRE_SEMAINES} semaines, du ${jourLong(FICHE.debut)} au ${jourLong(FICHE.fin)}`);

// ---------- Indicateurs clés ----------
const semainesEnRuptureMisesEnAvant = CHIFFRES.nombre_semaines_diffusion_en_rupture;
ecrireIndicateurs(document.getElementById("indicateurs"), [
  {libelle: "CA TTC", valeur: [euros(CHIFFRES.montant_ttc)],
   detail: [`dont ${euros(CHIFFRES.montant_pendant_diffusion)} en semaines mises en avant`]},
  {libelle: "Unités vendues", valeur: [nombre(CHIFFRES.quantite_vendue)],
   detail: [`${nombre(CHIFFRES.quantite_vendue / NOMBRE_SEMAINES, 1)} par semaine en moyenne`]},
  // Diffusions = lignes de fait_diffusions ; semaines = semaines DIFFÉRENTES (tête de gondole et vitrine la même semaine = 1).
  {libelle: "Mises en avant", valeur: [nombre(CHIFFRES.nombre_diffusions)],
   detail: [`${CHIFFRES.nombre_diffusions_tete_de_gondole} en tête de gondole`
     + (CHIFFRES.nombre_diffusions_vitrine ? ` + ${CHIFFRES.nombre_diffusions_vitrine} en vitrine` : "")
     + ` · ${pluriel(CHIFFRES.nombre_semaines_diffusion, "semaine")} différente${CHIFFRES.nombre_semaines_diffusion > 1 ? "s" : ""}`]},
  {libelle: "Moyenne hebdo : mise en avant / hors",
   valeur: [`${nombre(CHIFFRES.moyenne_semaine_diffusion, 1)} / ${nombre(CHIFFRES.moyenne_semaine_hors_diffusion, 1)}`],
   detail: ["écart brut ", {texte: ecart(CHIFFRES.ecart_brut_pourcent), classe: classeEcart(CHIFFRES.ecart_brut_pourcent)},
     ", non corrigé de la saison"]},
  {libelle: "Écart vs référence sans mise en avant",
   valeur: [{texte: ecart(CHIFFRES.ecart_reference_pourcent), classe: classeEcart(CHIFFRES.ecart_reference_pourcent)}],
   detail: ["corrigé de la saisonnalité (année précédente)" + (semainesEnRuptureMisesEnAvant
     ? ` · hors ${pluriel(semainesEnRuptureMisesEnAvant, "semaine")} en rupture` : "")]},
  {libelle: "Ruptures de stock", valeur: [nombre(CHIFFRES.nombre_semaines_rupture)],
   detail: [CHIFFRES.nombre_semaines_rupture ? `semaines · ${nombre(CHIFFRES.ventes_perdues)} ventes perdues` : "aucune sur la période"]},
]);

// ---------- Graphique des ventes par semaine ----------
(function graphiqueDesSemaines() {
  const graphique = document.getElementById("graphique-semaines");
  const largeurTotale = 1150, hauteurTotale = 420;
  const marge = {haut: 64, droite: 8, bas: 34, gauche: 40};
  // Les semaines qui suivent une mise en avant ont la même couleur que les semaines hors mise en avant.
  const couleurDuStatut = {diffusee: "var(--mise-en-avant)", apres: "var(--hors)", hors: "var(--hors)"};
  const libelleDuStatut = {diffusee: "semaine mise en avant",
    apres: `dans les ${DONNEES.semaines_apres} semaines après une mise en avant`, hors: "hors mise en avant"};

  const largeurUtile = largeurTotale - marge.gauche - marge.droite;
  const hauteurUtile = hauteurTotale - marge.haut - marge.bas;
  const pas = largeurUtile / NOMBRE_SEMAINES, largeurBarre = pas * 0.84;
  const positionHorizontale = (rang) => marge.gauche + rang * pas;
  const axe = graduation(Math.max(1, ...FICHE.semaines.map((semaine) => Math.max(semaine.quantite_vendue, semaine.reference ?? 0))));
  const positionVerticale = (valeur) => marge.haut + hauteurUtile * (1 - valeur / axe.maximum);
  const rangDeLaSemaine = Object.fromEntries(FICHE.semaines.map((semaine, rang) => [semaine.semaine, rang]));

  grilleHorizontale(graphique, axe, positionVerticale, marge.gauche, largeurTotale - marge.droite);

  // Bandes de mise en avant ; étiquettes sur 2 étages si deux bandes sont proches.
  const finDeLEtage = [-Infinity, -Infinity];
  for (const bande of FICHE.bandes) {
    const debut = positionHorizontale(rangDeLaSemaine[bande.debut]) - pas * 0.04;
    const fin = positionHorizontale(rangDeLaSemaine[bande.fin]) + pas * 0.88;
    creerSvg(graphique, "rect", {x: debut, y: marge.haut - 40, width: fin - debut, height: hauteurUtile + 40,
      fill: "var(--bande)", stroke: "var(--orange)", "stroke-opacity": 0.55});
    if (bande.ecart_pourcent !== null) {
      const texte = ecart(bande.ecart_pourcent), centre = (debut + fin) / 2, largeurEtiquette = texte.length * 7 + 14;
      const etage = centre - largeurEtiquette / 2 > finDeLEtage[0] + 4 ? 0 : 1;
      finDeLEtage[etage] = centre + largeurEtiquette / 2;
      const hautEtiquette = marge.haut - 34 + etage * 22;
      creerSvg(graphique, "rect", {x: centre - largeurEtiquette / 2, y: hautEtiquette, width: largeurEtiquette, height: 19,
        rx: 9.5, fill: "#fff", stroke: "var(--orange)"});
      creerSvg(graphique, "text", {x: centre, y: hautEtiquette + 13.5, "text-anchor": "middle", "font-size": 11.5,
        "font-weight": 700, fill: "var(--orange-texte)"}).textContent = texte;
    }
  }

  const zoneInfo = document.getElementById("info-semaines");
  let barreSelectionnee = null, moisPrecedent = null, positionDuDernierMois = -Infinity;
  FICHE.semaines.forEach((semaine, rang) => {
    const gauche = positionHorizontale(rang);
    const barre = creerSvg(graphique, "rect", {x: gauche, y: positionVerticale(semaine.quantite_vendue), width: largeurBarre,
      height: Math.max(0, positionVerticale(0) - positionVerticale(semaine.quantite_vendue)),
      fill: couleurDuStatut[semaine.statut], rx: 1.5});
    if (semaine.reference !== null) {
      creerSvg(graphique, "line", {x1: gauche - 1, x2: gauche + largeurBarre + 1, y1: positionVerticale(semaine.reference),
        y2: positionVerticale(semaine.reference), stroke: "var(--reference)", "stroke-width": 2, "stroke-dasharray": "3 3",
        "pointer-events": "none"});
    }
    // Zone de survol plus large que la barre.
    const zoneSurvol = creerSvg(graphique, "rect", {x: gauche - (pas - largeurBarre) / 2, y: marge.haut, width: pas,
      height: hauteurUtile, fill: "transparent"});
    zoneSurvol.addEventListener("mouseenter", () => {
      if (barreSelectionnee) barreSelectionnee.removeAttribute("stroke");
      barre.setAttribute("stroke", "#1f2430");
      barre.setAttribute("stroke-width", 1.6);
      barreSelectionnee = barre;
      const morceaux = [{gras: `Semaine du ${jourLong(semaine.semaine)}`},
        ` · ${pluriel(semaine.quantite_vendue, "unité")} vendue${semaine.quantite_vendue > 1 ? "s" : ""} · ${euros(semaine.montant_ttc)} TTC · `
        + libelleDuStatut[semaine.statut]];
      if (semaine.reference !== null) {
        const ecartSemaine = semaine.reference > 0 ? Math.round((semaine.quantite_vendue / semaine.reference - 1) * 100) : null;
        morceaux.push(` · référence sans mise en avant ≈ ${nombre(semaine.reference, 1)}`
          + (ecartSemaine !== null ? ` (${ecart(ecartSemaine)})` : ""));
      }
      if (semaine.rupture) morceaux.push(" · ", {texte: `rupture de stock, ${pluriel(semaine.ventes_perdues, "vente")} perdue${semaine.ventes_perdues > 1 ? "s" : ""}`, classe: "rouge"});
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

// ---------- Graphique des ventes par mois ----------
(function graphiqueDesMois() {
  const graphique = document.getElementById("graphique-mois");
  const largeurTotale = 560, hauteurTotale = 300;
  const marge = {haut: 10, droite: 6, bas: 30, gauche: 44};
  const largeurUtile = largeurTotale - marge.gauche - marge.droite;
  const hauteurUtile = hauteurTotale - marge.haut - marge.bas;
  const pas = largeurUtile / FICHE.mois.length, largeurBarre = pas * 0.72;
  const axe = graduation(Math.max(1, ...FICHE.mois.map((mois) => mois.quantite_totale)));
  const positionVerticale = (valeur) => marge.haut + hauteurUtile * (1 - valeur / axe.maximum);
  grilleHorizontale(graphique, axe, positionVerticale, marge.gauche, largeurTotale - marge.droite);

  const zoneInfo = document.getElementById("info-mois");
  let cadreSelection = null;
  FICHE.mois.forEach((mois, rang) => {
    const gauche = marge.gauche + rang * pas + (pas - largeurBarre) / 2;
    const quantiteSansMiseEnAvant = mois.quantite_totale - mois.quantite_avec_diffusion;
    const opacite = mois.partiel ? 0.5 : 1;    // mois incomplet : barre plus pâle
    creerSvg(graphique, "rect", {x: gauche, y: positionVerticale(quantiteSansMiseEnAvant), width: largeurBarre,
      height: positionVerticale(0) - positionVerticale(quantiteSansMiseEnAvant), fill: "var(--hors)", "fill-opacity": opacite, rx: 1.5});
    if (mois.quantite_avec_diffusion > 0) {
      creerSvg(graphique, "rect", {x: gauche, y: positionVerticale(mois.quantite_totale), width: largeurBarre,
        height: positionVerticale(quantiteSansMiseEnAvant) - positionVerticale(mois.quantite_totale),
        fill: "var(--mise-en-avant)", "fill-opacity": opacite, rx: 1.5});
    }
    creerSvg(graphique, "text", {x: gauche + largeurBarre / 2, y: hauteurTotale - 12, "text-anchor": "middle", "font-size": 11,
      fill: "var(--gris)"}).textContent = moisCourt(mois.mois + "-01") + (mois.partiel ? "*" : "");
    const zoneSurvol = creerSvg(graphique, "rect", {x: marge.gauche + rang * pas, y: marge.haut, width: pas,
      height: hauteurUtile, fill: "transparent"});
    zoneSurvol.addEventListener("mouseenter", () => {
      if (cadreSelection) cadreSelection.remove();
      cadreSelection = creerSvg(graphique, "rect", {x: gauche - 1, y: positionVerticale(mois.quantite_totale) - 1,
        width: largeurBarre + 2, height: positionVerticale(0) - positionVerticale(mois.quantite_totale) + 2, fill: "none",
        stroke: "#1f2430", "stroke-width": 1.5, rx: 2, "pointer-events": "none"});
      const semainesSans = mois.nombre_semaines - mois.nombre_semaines_diffusion;
      const morceaux = [{gras: moisLong(mois.mois)}, mois.partiel ? " (mois incomplet)" : "",
        ` · ${nombre(mois.quantite_totale)} unités · ${euros(mois.montant_ttc)} TTC · ${pluriel(mois.nombre_semaines, "semaine")}`,
        {retourALaLigne: true}];
      morceaux.push(mois.nombre_semaines_diffusion
        ? `dont ${nombre(mois.quantite_avec_diffusion)} unités sur ${pluriel(mois.nombre_semaines_diffusion, "semaine")} mise${mois.nombre_semaines_diffusion > 1 ? "s" : ""} en avant `
          + `(${nombre(mois.quantite_avec_diffusion / mois.nombre_semaines_diffusion, 1)} / sem.) et ${nombre(quantiteSansMiseEnAvant)} sur les autres `
          + `(${nombre(semainesSans ? quantiteSansMiseEnAvant / semainesSans : 0, 1)} / sem.)`
        : "aucune semaine mise en avant");
      afficherInfo(zoneInfo, morceaux);
    });
  });
  creerSvg(graphique, "line", {x1: marge.gauche, x2: largeurTotale - marge.droite, y1: positionVerticale(0),
    y2: positionVerticale(0), stroke: "#c9ccd3"});
  if (FICHE.mois.some((mois) => mois.partiel)) {
    document.getElementById("note-mois").textContent =
      `* mois incomplet : la période de ${NOMBRE_SEMAINES} semaines commence ou se termine en cours de mois.`;
  }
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
    {morceaux: [diffusion.emplacement, {retourALaLigne: true}, {texte: diffusion.campagne ?? "sans campagne", classe: "sous-titre"}]},
    {texte: nombre(diffusion.quantite_vendue), classe: "num"},
    {texte: nombre(diffusion.reference, 1), classe: "num"},
    {morceaux: [{gras: ecart(diffusion.ecart_pourcent)}], classe: "num " + classeEcart(diffusion.ecart_pourcent)},
    {morceaux: badges([
      {afficher: diffusion.type_emplacement === "Vitrine", texte: "vitrine", classe: "badge-vitrine"},
      {afficher: diffusion.rupture, texte: "rupture", classe: "badge-rupture"}])},
  ])));
})();

// ---------- Points d'attention (déduits des données) ----------
(function pointsDAttention() {
  const points = [];
  if (CHIFFRES.nombre_diffusions === 0) points.push(["Aucune mise en avant sur la période : impossible d'en mesurer l'effet."]);
  const diffusionsParLundi = {};
  for (const diffusion of FICHE.diffusions) diffusionsParLundi[diffusion.date_debut] = (diffusionsParLundi[diffusion.date_debut] || 0) + 1;
  if (Object.values(diffusionsParLundi).some((nombreDiffusions) => nombreDiffusions > 1)) {
    points.push([{gras: "Mises en avant simultanées : "}, "le produit est sur deux emplacements la même semaine (deux têtes de gondole, ou tête de gondole et vitrine). "
      + "L'effet propre de chaque emplacement ne peut pas être isolé : le tableau affiche le même écart pour les deux."]);
  }
  if (semainesEnRuptureMisesEnAvant) {
    points.push([{gras: "Mise en avant pendant une rupture : "}, `${pluriel(semainesEnRuptureMisesEnAvant, "semaine")} mise${semainesEnRuptureMisesEnAvant > 1 ? "s" : ""} `
      + "en avant alors que le produit était en rupture. Elle ne pouvait rien vendre : ces semaines sont exclues "
      + "de l'écart à la référence. Côté métier, c'est une mise en avant perdue : vérifier le stock avant de la programmer."]);
  }
  if (CHIFFRES.nombre_semaines_rupture) {
    points.push([{gras: "Ruptures : "}, `${pluriel(CHIFFRES.nombre_semaines_rupture, "semaine")} en rupture `
      + `(${nombre(CHIFFRES.ventes_perdues)} ventes perdues). Les ventes de ces semaines sous-estiment la demande réelle.`]);
  }
  points.push([{gras: "Écart brut ou écart corrigé : "}, `l'écart brut (${ecart(CHIFFRES.ecart_brut_pourcent)}) compare aux semaines `
    + "hors mise en avant de toute la période, saisons mélangées. L'écart à la référence sans mise en avant "
    + `(${ecart(CHIFFRES.ecart_reference_pourcent)}) compare à la même période de l'année précédente, recalée au niveau actuel.`]);
  ecrirePoints(document.getElementById("attention"), points);
})();
