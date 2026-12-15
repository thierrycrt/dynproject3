import { Injectable, signal } from '@angular/core';

// Nom sous lequel la clé est gardée dans l'onglet du navigateur.
const NOM_STOCKAGE = 'dynproject3-cle-api';

/**
 * Garde la clé API saisie à la connexion.
 * Elle est rangée dans sessionStorage : elle disparaît quand on ferme l'onglet.
 * Elle n'est jamais écrite dans le code ni envoyée ailleurs qu'à l'API.
 */
@Injectable({ providedIn: 'root' })
export class CleApiService {
  readonly cle = signal<string | null>(sessionStorage.getItem(NOM_STOCKAGE));

  enregistrer(cle: string): void {
    sessionStorage.setItem(NOM_STOCKAGE, cle);
    this.cle.set(cle);
  }

  effacer(): void {
    sessionStorage.removeItem(NOM_STOCKAGE);
    this.cle.set(null);
  }
}
