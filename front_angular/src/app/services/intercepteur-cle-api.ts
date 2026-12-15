import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, throwError } from 'rxjs';

import { ADRESSE_API } from '../configuration';
import { CleApiService } from './cle-api.service';

/**
 * Ajoute l'en-tête X-API-Key aux appels vers l'API, et seulement vers elle.
 * Si l'API répond 401 (clé refusée), on efface la clé et on retourne à l'écran de connexion.
 */
export const intercepteurCleApi: HttpInterceptorFn = (requete, suivant) => {
  if (!requete.url.startsWith(ADRESSE_API)) {
    return suivant(requete);
  }
  const serviceCle = inject(CleApiService);
  const routeur = inject(Router);
  const cle = serviceCle.cle();
  const requeteAvecCle = cle ? requete.clone({ setHeaders: { 'X-API-Key': cle } }) : requete;
  return suivant(requeteAvecCle).pipe(
    catchError((erreur: HttpErrorResponse) => {
      if (erreur.status === 401) {
        serviceCle.effacer();
        routeur.navigate(['/connexion']);
      }
      return throwError(() => erreur);
    }),
  );
};
