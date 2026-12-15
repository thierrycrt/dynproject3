import { Injectable, computed, signal } from '@angular/core';

/**
 * Filtres communs à toutes les pages : pharmacies et période.
 * Liste vide = toutes les pharmacies réelles ; mois vides = toute la période (choix par défaut de l'API).
 */
@Injectable({ providedIn: 'root' })
export class FiltresService {
  readonly pharmacies = signal<string[]>([]);
  readonly moisDebut = signal<string | null>(null);
  readonly moisFin = signal<string | null>(null);

  /** Paramètres d'adresse attendus par l'API : pharmacies (répété), moisDebut, moisFin. */
  readonly parametres = computed(() => {
    const parametres: Record<string, string | string[]> = {};
    if (this.pharmacies().length) {
      parametres['pharmacies'] = this.pharmacies();
    }
    if (this.moisDebut()) {
      parametres['moisDebut'] = this.moisDebut()!;
    }
    if (this.moisFin()) {
      parametres['moisFin'] = this.moisFin()!;
    }
    return parametres;
  });

  reinitialiser(): void {
    this.pharmacies.set([]);
    this.moisDebut.set(null);
    this.moisFin.set(null);
  }
}
