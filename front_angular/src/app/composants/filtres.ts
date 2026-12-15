import { Component, computed, inject } from '@angular/core';
import { httpResource } from '@angular/common/http';

import { ADRESSE_API } from '../configuration';
import { Pharmacie, VenteMensuelle } from '../modeles';
import { FiltresService } from '../services/filtres.service';
import { nomDuMois } from '../outils/format';

/** Choix des pharmacies et de la période, partagés par toutes les pages. */
@Component({
  selector: 'app-filtres',
  template: `
    <fieldset>
      <legend>Filtres</legend>
      <label>
        Du
        <select [value]="filtres.moisDebut() ?? ''" (change)="choisirMoisDebut($event)">
          <option value="">début</option>
          @for (mois of tousLesMois(); track mois) {
            <option [value]="mois">{{ nomDuMois(mois) }}</option>
          }
        </select>
      </label>
      <label>
        au
        <select [value]="filtres.moisFin() ?? ''" (change)="choisirMoisFin($event)">
          <option value="">fin</option>
          @for (mois of tousLesMois(); track mois) {
            <option [value]="mois">{{ nomDuMois(mois) }}</option>
          }
        </select>
      </label>
      <details>
        <summary>Pharmacies : {{ filtres.pharmacies().length ? filtres.pharmacies().length + ' choisie(s)' : 'toutes' }}</summary>
        <div class="liste">
          @for (pharmacie of pharmaciesReelles(); track pharmacie.codePharmacie) {
            <label>
              <input type="checkbox" [checked]="filtres.pharmacies().includes(pharmacie.codePharmacie)"
                     (change)="basculer(pharmacie.codePharmacie)" />
              {{ pharmacie.codePharmacie }} — {{ pharmacie.ville }}
            </label>
          }
        </div>
      </details>
      <button type="button" (click)="filtres.reinitialiser()">Tout afficher</button>
    </fieldset>
  `,
  styles: `
    fieldset { display: flex; flex-wrap: wrap; gap: 1rem; align-items: flex-start; border: 1px solid var(--bordure);
               border-radius: 8px; padding: .6rem 1rem; }
    .liste { display: grid; grid-template-columns: repeat(auto-fill, minmax(12rem, 1fr)); max-height: 12rem;
             overflow: auto; margin-top: .4rem; }
  `,
})
export class Filtres {
  protected readonly filtres = inject(FiltresService);
  protected readonly nomDuMois = nomDuMois;

  private readonly pharmacies = httpResource<Pharmacie[]>(() => `${ADRESSE_API}/pharmacies`);
  // La liste des mois vient des ventes mensuelles, sans filtre.
  private readonly ventesMensuelles = httpResource<VenteMensuelle[]>(() => `${ADRESSE_API}/ventes/mensuelles`);

  protected readonly pharmaciesReelles = computed(() =>
    (this.pharmacies.value() ?? []).filter((pharmacie) => !pharmacie.estPharmacieTest));
  protected readonly tousLesMois = computed(() => (this.ventesMensuelles.value() ?? []).map((vente) => vente.mois));

  protected basculer(codePharmacie: string): void {
    this.filtres.pharmacies.update((choisies) =>
      choisies.includes(codePharmacie) ? choisies.filter((code) => code !== codePharmacie) : [...choisies, codePharmacie]);
  }

  protected choisirMoisDebut(evenement: Event): void {
    this.filtres.moisDebut.set((evenement.target as HTMLSelectElement).value || null);
  }

  protected choisirMoisFin(evenement: Event): void {
    this.filtres.moisFin.set((evenement.target as HTMLSelectElement).value || null);
  }
}
