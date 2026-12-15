import { httpResource } from '@angular/common/http';
import { Component, computed, inject } from '@angular/core';

import { BarresHorizontales } from '../composants/barres-horizontales';
import { CourbeMensuelle } from '../composants/courbe-mensuelle';
import { EtatChargement } from '../composants/etat-chargement';
import { Filtres } from '../composants/filtres';
import { Indicateur } from '../composants/indicateur';
import { ADRESSE_API } from '../configuration';
import { Indicateurs, VenteCategorie, VenteMensuelle, VentePharmacie } from '../modeles';
import { decimal, euros, eurosCentimes, millionsEuros, nombre, pourcentage } from '../outils/format';
import { FiltresService } from '../services/filtres.service';

@Component({
  selector: 'app-vue-ensemble',
  imports: [BarresHorizontales, CourbeMensuelle, EtatChargement, Filtres, Indicateur],
  template: `
    <h1>Vue d'ensemble</h1>
    <app-filtres />
    <app-etat-chargement [chargement]="indicateurs.isLoading()" [erreur]="indicateurs.error()" />
    @if (indicateurs.value(); as valeurs) {
      <div class="cartes">
        <app-indicateur titre="Chiffre d'affaires TTC" [valeur]="millionsEuros(valeurs.chiffreAffairesTtc)"
                        [aide]="euros(valeurs.chiffreAffairesTtc)" />
        <app-indicateur titre="Marge estimée HT" [valeur]="millionsEuros(valeurs.margeEstimeeHt)"
                        [aide]="euros(valeurs.margeEstimeeHt)" />
        <app-indicateur titre="Taux de marge" [valeur]="pourcentage(valeurs.tauxDeMarge)" />
        <app-indicateur titre="Tickets" [valeur]="nombre(valeurs.nombreTickets)" />
        <app-indicateur titre="Panier moyen TTC" [valeur]="eurosCentimes(valeurs.panierMoyenTtc)" />
      </div>
    }

    <h2>Chiffre d'affaires par mois</h2>
    @if (ventesMensuelles.value(); as mois) {
      <app-courbe-mensuelle titre="Chiffre d'affaires TTC par mois" [format]="euros"
                            [points]="pointsMensuels()" />
      <details>
        <summary>Voir les données</summary>
        <table>
          <thead><tr><th>Mois</th><th>CA TTC</th><th>Marge HT</th></tr></thead>
          <tbody>
            @for (ligne of mois; track ligne.mois) {
              <tr><td>{{ ligne.mois }}</td><td>{{ euros(ligne.chiffreAffairesTtc) }}</td><td>{{ euros(ligne.margeEstimeeHt) }}</td></tr>
            }
          </tbody>
        </table>
      </details>
    }

    <div class="deux-colonnes">
      <section>
        <h2>Par catégorie</h2>
        <app-barres-horizontales [lignes]="lignesCategories()" [format]="euros" />
      </section>
      <section>
        <h2>Par pharmacie</h2>
        <app-barres-horizontales [lignes]="lignesPharmacies()" [format]="euros" />
      </section>
    </div>
  `,
  styles: `
    .cartes { display: flex; flex-wrap: wrap; gap: 1rem; margin: 1rem 0; }
    .deux-colonnes { display: grid; grid-template-columns: repeat(auto-fit, minmax(28rem, 1fr)); gap: 2rem; }
  `,
})
export class VueEnsemble {
  private readonly filtres = inject(FiltresService);
  protected readonly euros = euros;
  protected readonly eurosCentimes = eurosCentimes;
  protected readonly millionsEuros = millionsEuros;
  protected readonly nombre = nombre;
  protected readonly pourcentage = pourcentage;

  // Chaque appel se relance tout seul quand un filtre change.
  protected readonly indicateurs = httpResource<Indicateurs>(() => ({
    url: `${ADRESSE_API}/ventes/indicateurs`, params: this.filtres.parametres() }));
  protected readonly ventesMensuelles = httpResource<VenteMensuelle[]>(() => ({
    url: `${ADRESSE_API}/ventes/mensuelles`, params: this.filtres.parametres() }));
  private readonly ventesCategories = httpResource<VenteCategorie[]>(() => ({
    url: `${ADRESSE_API}/ventes/categories`, params: this.filtres.parametres() }));
  private readonly ventesPharmacies = httpResource<VentePharmacie[]>(() => ({
    url: `${ADRESSE_API}/ventes/pharmacies`, params: this.filtres.parametres() }));

  protected readonly pointsMensuels = computed(() =>
    (this.ventesMensuelles.value() ?? []).map((ligne) => ({ mois: ligne.mois, valeur: ligne.chiffreAffairesTtc })));
  protected readonly lignesCategories = computed(() =>
    (this.ventesCategories.value() ?? []).map((ligne) => ({
      libelle: ligne.categorie, valeur: ligne.chiffreAffairesTtc,
      detail: `marge ${decimal(ligne.tauxDeMargePourcent)} %` })));
  protected readonly lignesPharmacies = computed(() =>
    (this.ventesPharmacies.value() ?? []).map((ligne) => ({
      libelle: ligne.pharmacie, valeur: ligne.chiffreAffairesTtc,
      detail: `panier moyen ${eurosCentimes(ligne.panierMoyenTtc)}, ${decimal(ligne.ticketsParJour)} tickets par jour` })));
}
