import { HttpErrorResponse } from '@angular/common/http';

import { Probleme } from '../modeles';

/** Transforme une erreur HTTP en phrase lisible pour l'utilisateur. */
export function messageErreur(erreur: unknown): string {
  if (!(erreur instanceof HttpErrorResponse)) {
    return 'Erreur inattendue.';
  }
  if (erreur.status === 0) {
    return "L'API ne répond pas. Est-elle lancée sur http://127.0.0.1:8000 ?";
  }
  const probleme = erreur.error as Partial<Probleme> | null;
  if (erreur.status === 503) {
    return probleme?.detail ?? 'Service momentanément indisponible, réessaie dans un instant.';
  }
  return probleme?.detail ? `${probleme.title ?? 'Erreur'} : ${probleme.detail}` : `Erreur ${erreur.status}.`;
}
