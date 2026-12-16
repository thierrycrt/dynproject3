// Page 3 : ventes de toutes les têtes de gondole et vitrines d'une pharmacie (V2 : moy_ventes_tgs.py).
// Un sélecteur bascule entre 3, 6, 12 et 24 derniers mois : tout est déjà calculé dans la page.

const PERIODES = DONNEES.periodes;
const COULEURS = DONNEES.couleurs;               // les 8 premiers emplacements de la période par défaut
const couleurDeLEmplacement = (code) => COULEURS[code] || DONNEES.couleur_autres;
const jourAvecTirets = (texteDate) => dateDuJour(texteDate).toLocaleDateString("fr-FR",
  {day: "2-digit", month: "2-digit", year: "numeric"}).replaceAll("/", "-");
// Dimanche de la dernière semaine de la période.
function dernierJour(periode) {
  const lundi = dateDuJour(periode.performance.fin);
  lundi.setDate(lundi.getDate() + 6);
  return lundi.toISOString().slice(0, 10);
}

// ---------- Sélecteur de période ----------
const selecteur = document.getElementById("choix-periode");
selecteur.replaceChildren(...PERIODES.map((periode, rang) => {
  const option = creerElement("option", {attributs: {value: rang},
    texte: `${periode.libelle} · ${jourLong(periode.performance.debut)} → ${jourLong(dernierJour(periode))}`});
  option.selected = periode.par_defaut;
  return option;
}));
selecteur.addEventListener("change", () => afficher(PERIODES[Number(selecteur.value)]));

// ---------- Bloc 1 : indicateurs globaux ----------
function blocIndicateurs(periode) {
  const chiffres = periode.performance.indicateurs;
  const texteDeLaPeriode = `Période du ${jourAvecTirets(periode.performance.debut)} au ${jourAvecTirets(dernierJour(periode))}`;
  const partEnHausse = chiffres.nombre_produits ? chiffres.nombre_produits_en_hausse / chiffres.nombre_produits * 100 : null;
  const cartes = [
    {titre: "Évolution du chiffre d'affaires", valeur: [avecSigne(chiffres.evolution_montant_pourcent, " %", 1)],
     ligne1: `CA avec mise en avant : ${euros(chiffres.montant_avec_mise_en_avant)}`,
     ligne2: `CA de référence : ${euros(chiffres.montant_reference)} · Gain : ${avecSigne(chiffres.montant_additionnel, " €")}`},
    {titre: "CA additionnel", valeur: [avecSigne(chiffres.montant_additionnel, " €")],
     ligne1: `CA total des semaines mises en avant : ${euros(chiffres.montant_avec_mise_en_avant)}`,
     ligne2: `CA de référence : ${euros(chiffres.montant_reference)} · Évolution : ${avecSigne(chiffres.evolution_montant_pourcent, " %", 1)}`},
    {titre: "Évolution des volumes de vente", valeur: [avecSigne(chiffres.evolution_quantite_pourcent, " %", 1)],
     ligne1: `Volume avec mise en avant : ${nombre(chiffres.quantite_avec_mise_en_avant)} unités`,
     ligne2: `Volume de référence : ${nombre(chiffres.quantite_reference)} unités · Gain : ${avecSigne(chiffres.quantite_additionnelle)} unités`},
    {titre: "Produits en hausse", valeur: [`${chiffres.nombre_produits_en_hausse}/${chiffres.nombre_produits}`,
       creerElement("small", {texte: `${nombre(partEnHausse, 1)} %`})],
     ligne1: "Produits vendus au-dessus de leur référence", ligne2: "sur leurs semaines de mise en avant"},
  ];
  document.getElementById("indicateurs").replaceChildren(...cartes.map((carte) => creerElement("div", {classe: "indicateur"}, [
    creerElement("div", {classe: "indicateur-titre", texte: carte.titre}),
    creerElement("div", {classe: "indicateur-periode", texte: texteDeLaPeriode}),
    creerElement("div", {classe: "carte"}, [
      creerElement("div", {classe: "valeur"}, carte.valeur.map((morceau) => typeof morceau === "string" ? document.createTextNode(morceau) : morceau)),
      creerElement("div", {classe: "ligne1", texte: carte.ligne1}),
      creerElement("div", {classe: "ligne2", texte: carte.ligne2}),
    ]),
  ])));
}

// ---------- Bloc 2 : tableau par emplacement, triable ----------
const COLONNES = [
  {cle: "libelle", titre: "Emplacement", numerique: false},
  {cle: "nombre_diffusions", titre: "Mises en avant", numerique: true},
  {cle: "gain_moyen_pourcent", titre: "Gain moyen", numerique: true},
  {cle: "montant_additionnel", titre: "CA additionnel", numerique: true},
  {cle: "rentabilite", titre: "Rentabilité", numerique: true},
];
let tri = {cle: "montant_additionnel", decroissant: true};
let periodeAffichee = null;

function blocTableau(periode) {
  periodeAffichee = periode;
  document.getElementById("entetes").replaceChildren(...COLONNES.map((colonne) => {
    const entete = creerElement("th", {classe: (colonne.numerique ? "num " : "") + (tri.cle === colonne.cle ? "actif" : ""),
      texte: colonne.titre});
    if (tri.cle === colonne.cle) entete.append(creerElement("span", {classe: "fleche", texte: tri.decroissant ? "↓" : "↑"}));
    entete.addEventListener("click", () => {
      tri = {cle: colonne.cle, decroissant: tri.cle === colonne.cle ? !tri.decroissant : colonne.numerique};
      blocTableau(periodeAffichee);
    });
    return entete;
  }));

  const emplacements = periode.performance.par_emplacement;
  const lignes = [...emplacements].sort((premier, second) => {
    const valeurA = premier[tri.cle] ?? -Infinity, valeurB = second[tri.cle] ?? -Infinity;
    const comparaison = typeof valeurA === "string" ? valeurA.localeCompare(valeurB, "fr") : valeurA - valeurB;
    return tri.decroissant ? -comparaison : comparaison;
  });
  const gainMaximum = Math.max(1, ...emplacements.map((emplacement) => emplacement.gain_moyen_pourcent ?? 0));
  document.getElementById("lignes").replaceChildren(...lignes.map((emplacement) => {
    const largeurPiste = emplacement.gain_moyen_pourcent === null ? 0 : Math.max(0, emplacement.gain_moyen_pourcent) / gainMaximum * 100;
    const remplissage = creerElement("i");
    remplissage.style.width = `${largeurPiste}%`;
    const rentabilite = emplacement.rentabilite === null ? document.createTextNode("—")
      : creerElement("span", {classe: "badge " + (emplacement.rentabilite >= 1 ? "badge-rentable" : "badge-non-rentable"),
          texte: `× ${nombre(emplacement.rentabilite, 1)}`});
    return creerElement("tr", {attributs: {title: `${pluriel(emplacement.nombre_produits, "produit")} · `
        + `${semainesProduit(emplacement.nombre_semaines_produit)} · occupation ${emplacement.taux_occupation_pourcent} % · `
        + `CA des semaines mises en avant ${euros(emplacement.montant_ttc)}`}}, [
      creerElement("td", {classe: "emplacement"}, [
        creerElement("b", {}, [creerElement("span", {classe: "pastille", couleurDeFond: couleurDeLEmplacement(emplacement.code_emplacement)}),
          emplacement.code_emplacement]),
        creerElement("span", {classe: "libelle", texte: emplacement.libelle})]),
      creerElement("td", {classe: "num", texte: emplacement.nombre_diffusions}),
      creerElement("td", {classe: "num"}, [creerElement("div", {classe: "gain"}, [
        creerElement("div", {classe: "piste"}, [remplissage]),
        creerElement("b", {texte: avecSigne(emplacement.gain_moyen_pourcent, " %")})])]),
      creerElement("td", {classe: "num"}, [creerElement("b", {texte: avecSigne(emplacement.montant_additionnel, " €")})]),
      creerElement("td", {classe: "num"}, [rentabilite]),
    ]);
  }));
}

// ---------- Bloc 3 : CA additionnel mois par mois, barres empilées par emplacement ----------
function blocMois(periode) {
  const graphique = document.getElementById("graphique-mois");
  graphique.replaceChildren();
  const largeurTotale = 1180, hauteurTotale = 360;
  const marge = {haut: 26, droite: 8, bas: 30, gauche: 64};
  // Emplacements en couleur, puis "AUTRES" seulement s'il existe des emplacements sans couleur.
  const avecAutres = periode.performance.par_emplacement.some((emplacement) => !COULEURS[emplacement.code_emplacement]);
  const series = DONNEES.ordre_des_series.filter((serie) => serie !== "AUTRES" || avecAutres);
  // Regroupe les emplacements sans couleur dans « AUTRES ».
  const mois = periode.performance.mensuel.map((unMois) => {
    const valeurs = {};
    for (const [code, valeur] of Object.entries(unMois.par_emplacement)) {
      const serie = COULEURS[code] ? code : "AUTRES";
      valeurs[serie] = (valeurs[serie] || 0) + valeur;
    }
    const positif = series.reduce((somme, serie) => somme + Math.max(0, valeurs[serie] || 0), 0);
    const negatif = series.reduce((somme, serie) => somme + Math.min(0, valeurs[serie] || 0), 0);
    return {...unMois, valeurs, positif, negatif, total: positif + negatif};
  });
  const maximum = Math.max(1, ...mois.map((unMois) => unMois.positif));
  const minimum = Math.min(0, ...mois.map((unMois) => unMois.negatif));
  const pasDeGraduation = graduation(Math.max(100, maximum - minimum)).pas;
  // Petits gains négatifs : on descend juste ce qu'il faut sous zéro.
  const bas = minimum < 0 ? minimum * 1.2 : 0;
  const haut = Math.ceil(maximum / pasDeGraduation) * pasDeGraduation;
  const hauteurUtile = hauteurTotale - marge.haut - marge.bas, largeurUtile = largeurTotale - marge.gauche - marge.droite;
  const positionVerticale = (valeur) => marge.haut + hauteurUtile * (haut - valeur) / (haut - bas);
  for (let valeur = Math.ceil(bas / pasDeGraduation) * pasDeGraduation + 0; valeur <= haut; valeur += pasDeGraduation) {   // « + 0 » évite « -0 »
    creerSvg(graphique, "line", {x1: marge.gauche, x2: largeurTotale - marge.droite, y1: positionVerticale(valeur),
      y2: positionVerticale(valeur), stroke: valeur === 0 ? "#c9ccd3" : "var(--grille)"});
    creerSvg(graphique, "text", {x: marge.gauche - 8, y: positionVerticale(valeur) + 4, "text-anchor": "end", "font-size": 11,
      fill: "var(--gris)"}).textContent = nombre(valeur) + " €";
  }
  const pas = largeurUtile / mois.length, largeurBarre = Math.min(pas * 0.62, 66);
  const zoneInfo = document.getElementById("info-mois");
  let fondSelection = null;
  mois.forEach((unMois, rang) => {
    const gauche = marge.gauche + rang * pas + (pas - largeurBarre) / 2;
    let cumulPositif = 0, cumulNegatif = 0;
    const seriesPresentes = series.filter((serie) => Math.abs(unMois.valeurs[serie] || 0) >= 0.5);
    seriesPresentes.forEach((serie, position) => {
      const valeur = unMois.valeurs[serie];
      let haut0, bas0;
      if (valeur >= 0) { haut0 = positionVerticale(cumulPositif + valeur); bas0 = positionVerticale(cumulPositif); cumulPositif += valeur; }
      else { haut0 = positionVerticale(cumulNegatif); bas0 = positionVerticale(cumulNegatif + valeur); cumulNegatif += valeur; }
      // 2 px de fond entre deux segments.
      creerSvg(graphique, "rect", {x: gauche, y: haut0, width: largeurBarre,
        height: Math.max(0, bas0 - haut0 - (position < seriesPresentes.length - 1 ? 2 : 0)),
        fill: serie === "AUTRES" ? DONNEES.couleur_autres : COULEURS[serie], rx: 2});
    });
    creerSvg(graphique, "text", {x: gauche + largeurBarre / 2, y: positionVerticale(unMois.positif) - 7, "text-anchor": "middle",
      "font-size": 11.5, "font-weight": 700, fill: "#2b3240"}).textContent = nombre(Math.round(unMois.total)) + " €";
    creerSvg(graphique, "text", {x: gauche + largeurBarre / 2, y: hauteurTotale - 10, "text-anchor": "middle", "font-size": 11.5,
      fill: "var(--gris)"}).textContent = moisCourt(unMois.mois + "-01") + (unMois.partiel ? "*" : "");
    const zoneSurvol = creerSvg(graphique, "rect", {x: marge.gauche + rang * pas, y: marge.haut, width: pas,
      height: hauteurUtile, fill: "transparent"});
    zoneSurvol.addEventListener("mouseenter", () => {
      if (fondSelection) fondSelection.remove();
      fondSelection = creerSvg(graphique, "rect", {x: gauche - 3, y: marge.haut, width: largeurBarre + 6, height: hauteurUtile,
        fill: "#1f2430", "fill-opacity": 0.05, "pointer-events": "none"});
      const details = Object.entries(unMois.par_emplacement).filter(([, valeur]) => Math.abs(valeur) >= 0.5)
        .sort((premier, second) => second[1] - premier[1]);
      const morceaux = [{gras: moisLong(unMois.mois)}, unMois.partiel ? " (mois incomplet)" : "",
        ` · CA additionnel ${avecSigne(unMois.total, " €")}`, {retourALaLigne: true}];
      if (!details.length) morceaux.push("aucune mise en avant");
      details.forEach(([code, valeur], position) => {
        if (position > 0) morceaux.push("   ");
        morceaux.push({pastille: couleurDeLEmplacement(code)}, `${code} ${avecSigne(valeur, " €")}`);
      });
      afficherInfo(zoneInfo, morceaux);
    });
  });
  document.getElementById("legende").replaceChildren(...series.map((serie) => creerElement("span", {}, [
    creerElement("span", {classe: "pastille", couleurDeFond: serie === "AUTRES" ? DONNEES.couleur_autres : COULEURS[serie]}),
    serie === "AUTRES" ? "Autres emplacements" : serie])));
  document.getElementById("note-mois").textContent = mois.some((unMois) => unMois.partiel)
    ? "* mois incomplet : la période commence ou se termine en cours de mois." : "";
}

// ---------- Méthode et limites ----------
function blocMethode(periode) {
  const chiffres = periode.performance.indicateurs;
  ecrirePoints(document.getElementById("methode"), [
    [{gras: "Référence sans mise en avant"}, " : ventes de la même période l'année précédente (lissées sur 3 semaines), recalées sur le niveau "
      + "des 4 semaines avant la mise en avant. ", {gras: "CA de référence"}, " = référence × prix pratiqué la semaine."],
    [{gras: "Semaines en rupture exclues"}, ` des évolutions et des gains (${semainesProduit(chiffres.nombre_semaines_rupture_exclues)} sur cette période).`],
    [{gras: "Produit sur deux emplacements la même semaine"}, " (tête de gondole + vitrine) : compté une fois dans le global, "
      + "gain partagé à parts égales entre les emplacements."],
    [{gras: "Rentabilité"}, ` = CA additionnel ÷ (semaines-produit × ${nombre(chiffres.cout_semaine)} €). Ce coût est une `,
      {gras: "hypothèse"}, " : aucun tarif n'existe dans les données."],
  ]);
}

function afficher(periode) {
  blocIndicateurs(periode);
  blocTableau(periode);
  blocMois(periode);
  blocMethode(periode);
}
afficher(PERIODES.find((periode) => periode.par_defaut) || PERIODES[0]);
