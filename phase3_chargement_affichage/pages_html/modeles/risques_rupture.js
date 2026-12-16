// Page 4 : risque de rupture de stock (V2 : risque_rupture.py et la tuile de generer_tuile.py).
// La simulation est faite en phase 2 ; la page choisit l'horizon, le niveau et le nombre de produits sans recalcul.

const RISQUES = DONNEES.risques;
const COMPTEURS = RISQUES.compteurs;
const PRODUITS = RISQUES.produits;
const HORIZONS = DONNEES.horizons;
const COULEURS_RISQUE = DONNEES.couleurs_risque;
const choix = {horizon: HORIZONS[0], niveau: "", nombre: 50};
// Probabilité en %, tronquée comme en V2 : 99,5 % -> 99 %
const pourcent = (probabilite) => estVide(probabilite) ? "—" : `${Math.floor(probabilite * 100)} %`;
const dateDuCalcul = COMPTEURS.date_calcul ? jourLong(String(COMPTEURS.date_calcul).slice(0, 10)) : "—";

// ---------- En-tête ----------
ecrireEntete("Risque de rupture de stock",
  `Calcul du ${dateDuCalcul} · ${pluriel(COMPTEURS.produits_simules ?? 0, "produit")} en stock simulé${(COMPTEURS.produits_simules ?? 0) > 1 ? "s" : ""} · `
  + `${pluriel(COMPTEURS.ruptures_actuelles ?? 0, "produit")} déjà en rupture`);

// ---------- Listes de choix ----------
function remplirListe(identifiant, valeurs, cle) {
  const liste = document.getElementById(identifiant);
  liste.replaceChildren(...valeurs.map(([valeur, texte]) => creerElement("option", {texte, attributs: {value: valeur}})));
  liste.value = String(choix[cle]);
  liste.addEventListener("change", () => {
    choix[cle] = typeof choix[cle] === "number" ? Number(liste.value) : liste.value;
    afficher();
  });
}
remplirListe("choix-horizon", HORIZONS.map((horizon) => [horizon, `${horizon} jours`]), "horizon");
remplirListe("choix-niveau", [["", "tous"], ...Object.keys(COULEURS_RISQUE).map((niveau) => [niveau, niveau])], "niveau");
remplirListe("choix-nombre", [[20, "20"], [50, "50"], [200, "200"], [100000, "tous"]], "nombre");

// ---------- Indicateurs ----------
function blocIndicateurs() {
  ecrireIndicateurs(document.getElementById("indicateurs"), [
    {libelle: "Déjà en rupture", valeur: [nombre(COMPTEURS.ruptures_actuelles)], detail: ["stock à 0 la dernière semaine : non simulés"]},
    ...HORIZONS.map((horizon) => ({libelle: `Rupture probable à ${horizon} jours`,
      valeur: [{texte: nombre(COMPTEURS[`rupture_probable_${horizon}j`]), classe: horizon === choix.horizon ? "negatif" : ""}],
      detail: [`${nombre(COMPTEURS[`a_surveiller_${horizon}j`])} à surveiller (20 à 50 %)`]})),
    {libelle: "Produits simulés", valeur: [nombre(COMPTEURS.produits_simules)], detail: [`calcul du ${dateDuCalcul}`]},
  ]);
}

// Produits du plus au moins risqué à l'horizon choisi ; à égalité, la plus faible couverture (règle de la V2).
function produitsTries() {
  const horizon = choix.horizon;
  return [...PRODUITS].sort((premier, second) =>
    second[`proba_rupture_${horizon}j`] - premier[`proba_rupture_${horizon}j`]
    || (premier.couverture_jours ?? Infinity) - (second.couverture_jours ?? Infinity));
}

// ---------- Tuile « Couverture produits à risque » ----------
function blocTuile(tries) {
  const horizon = choix.horizon;
  const lignes = tries.slice(0, DONNEES.nombre_lignes_tuile).map((produit) => {
    const couleur = COULEURS_RISQUE[produit[`risque_${horizon}j`]];
    const probabilite = produit[`proba_rupture_${horizon}j`];
    const valeur = creerElement("span", {classe: "tuile-valeur",
      texte: estVide(produit.couverture_jours) || produit.couverture_jours < 1 ? "0" : nombre(produit.couverture_jours, 0)},
      [creerElement("small", {texte: " j"})]);
    valeur.style.color = couleur;
    return creerElement("li", {classe: "tuile-ligne", attributs: {title: `Stock ${produit.stock_actuel} · `
        + `en-cours ${produit.en_cours_fournisseur} · risque ${pourcent(probabilite)} à ${horizon} j`}}, [
      creerElement("span", {classe: "tuile-point", couleurDeFond: couleur}),
      creerElement("span", {classe: "tuile-libelle", texte: produit.libelle},
        [creerElement("small", {texte: `${produit.code_produit} · ${pourcent(probabilite)}`})]),
      valeur,
    ]);
  });
  document.getElementById("tuile").replaceChildren(creerElement("div", {classe: "tuile"}, [
    creerElement("h3", {texte: "Couverture produits à risque"}),
    creerElement("div", {classe: "sous-titre", texte: `Jours de stock restants · risque à ${horizon} j · calcul du ${dateDuCalcul} · `
      + `${nombre(COMPTEURS[`rupture_probable_${horizon}j`])} probable(s), ${nombre(COMPTEURS[`a_surveiller_${horizon}j`])} à surveiller · `
      + `${nombre(COMPTEURS.ruptures_actuelles)} déjà en rupture (non affichés)`}),
    creerElement("ul", {}, lignes.length ? lignes : [creerElement("li", {classe: "tuile-ligne", texte: "Aucune donnée"})]),
    creerElement("div", {classe: "tuile-legende"}, Object.entries(COULEURS_RISQUE).map(([niveau, couleur]) =>
      creerElement("span", {}, [creerElement("i", {couleurDeFond: couleur}), niveau]))),
  ]));
}

// ---------- Tableau des produits ----------
function blocTableau(tries) {
  const horizon = choix.horizon;
  const retenus = tries.filter((produit) => !choix.niveau || produit[`risque_${horizon}j`] === choix.niveau);
  const affiches = retenus.slice(0, choix.nombre);
  document.getElementById("titre-tableau").textContent = `Produits les plus à risque à ${horizon} jours`;
  const titres = ["Risque", "Produit", "Stock", "En-cours", "Demande / jour", "Couverture",
    ...HORIZONS.map((autre) => `${autre} j`), `Sans commande ${horizon} j`, "1re rupture"];
  document.getElementById("entetes").replaceChildren(...titres.map((titre, rang) =>
    creerElement("th", {classe: rang >= 2 ? "num" : "", texte: titre})));
  const corps = document.getElementById("tableau-produits");
  if (!affiches.length) {
    corps.replaceChildren(creerElement("tr", {}, [creerElement("td", {texte: "Aucun produit à ce niveau de risque.",
      classe: "sous-titre", attributs: {colspan: titres.length}})]));
  } else {
    corps.replaceChildren(...affiches.map((produit) => ligneDeTableau([
      {morceaux: [{pastille: COULEURS_RISQUE[produit[`risque_${horizon}j`]]}, produit[`risque_${horizon}j`]]},
      {morceaux: [{gras: produit.code_produit}, ` ${produit.libelle}`, {retourALaLigne: true},
        {texte: `${produit.categorie} · ${produit.marque} · ${produit.code_fournisseur}`, classe: "sous-titre"}]},
      {texte: nombre(produit.stock_actuel), classe: "num"},
      {texte: nombre(produit.en_cours_fournisseur), classe: "num"},
      {texte: nombre(produit.demande_moyenne_jour, 2), classe: "num"},
      {texte: `${nombre(produit.couverture_jours, 1)} j`, classe: "num"},
      ...HORIZONS.map((autre) => autre === horizon
        ? {morceaux: [{gras: pourcent(produit[`proba_rupture_${autre}j`])}], classe: "num"}
        : {texte: pourcent(produit[`proba_rupture_${autre}j`]), classe: "num"}),
      {texte: pourcent(produit[`proba_sans_commande_${horizon}j`]), classe: "num"},
      {texte: estVide(produit.jour_rupture_median) ? "—" : `j+${Math.round(produit.jour_rupture_median)}`, classe: "num"},
    ])));
  }
  document.getElementById("note-tableau").textContent =
    `${nombre(affiches.length)} produit${affiches.length > 1 ? "s" : ""} affiché${affiches.length > 1 ? "s" : ""} sur ${nombre(retenus.length)}.`;
}

// ---------- Méthode ----------
ecrirePoints(document.getElementById("methode"), [
  ["Demande prévue : ", {gras: "niveau des 8 dernières semaines × saisonnalité de la catégorie"},
    ", avec l'incertitude mesurée sur les semaines passées."],
  ["Approvisionnement : commandes en cours et futures commandes selon la ", {gras: "règle habituelle du produit"},
    " (en semaines de couverture), avec les retards et les non-livraisons observés chez le fournisseur."],
  [{gras: "1 000 scénarios"}, " simulés jour par jour : la probabilité est la part des scénarios où le stock tombe à 0."],
  ["Seuils : ", {gras: "probable"}, " à partir de 50 %, ", {gras: "à surveiller"}, " de 20 à 50 %."],
  ["Les produits ", {gras: "déjà en rupture"}, " ne sont pas simulés : ils sont seulement comptés."],
]);

function afficher() {
  const tries = produitsTries();
  blocIndicateurs();
  blocTuile(tries);
  blocTableau(tries);
}
afficher();
