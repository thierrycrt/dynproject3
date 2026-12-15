// Appels à l'API, avec la clé dans l'en-tête X-API-Key.
//
// La clé est gardée dans sessionStorage : elle disparaît quand on ferme l'onglet.
// Elle n'est envoyée qu'à l'API, jamais à un autre site.

// Le front est servi par l'API elle-même (http://127.0.0.1:8000/front/) : même adresse, pas de souci de CORS.
// S'il est servi ailleurs (http://localhost:4200), il appelle l'API locale.
export const ADRESSE_API = window.location.port === '8000'
  ? `${window.location.origin}/api/v1`
  : 'http://127.0.0.1:8000/api/v1';

const NOM_STOCKAGE = 'dynproject3-cle-api';

export function lireCle() {
  return sessionStorage.getItem(NOM_STOCKAGE);
}

export function enregistrerCle(cle) {
  sessionStorage.setItem(NOM_STOCKAGE, cle);
}

export function effacerCle() {
  sessionStorage.removeItem(NOM_STOCKAGE);
}

/** Erreur lisible, avec le code HTTP. */
export class ErreurApi extends Error {
  constructor(statut, message) {
    super(message);
    this.statut = statut;
  }
}

/**
 * Lit une route de l'API et renvoie le JSON.
 * chemin : par exemple « /ventes/indicateurs » ; parametres : objet, les listes sont répétées (?pharmacies=A&pharmacies=B).
 */
export async function lire(chemin, parametres = {}, cle = lireCle()) {
  const adresse = new URL(`${ADRESSE_API}${chemin}`);
  for (const [nom, valeur] of Object.entries(parametres)) {
    for (const element of Array.isArray(valeur) ? valeur : [valeur]) {
      if (element !== null && element !== undefined && element !== '') {
        adresse.searchParams.append(nom, element);
      }
    }
  }
  let reponse;
  try {
    reponse = await fetch(adresse, { headers: cle ? { 'X-API-Key': cle } : {} });
  } catch {
    throw new ErreurApi(0, "L'API ne répond pas. Est-elle lancée sur http://127.0.0.1:8000 ?");
  }
  if (reponse.ok) {
    return reponse.json();
  }
  // Les erreurs de l'API suivent le format « problem+json » : { title, detail }.
  const probleme = await reponse.json().catch(() => ({}));
  if (reponse.status === 401) {
    effacerCle();
    window.dispatchEvent(new Event('cle-refusee'));
  }
  throw new ErreurApi(reponse.status, probleme.detail ?? `Erreur ${reponse.status}.`);
}
