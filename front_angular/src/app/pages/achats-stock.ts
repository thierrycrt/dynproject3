import { httpResource } from '@angular/common/http';
import { Component, computed, inject, signal } from '@angular/core';

import { BarresHorizontales } from '../composants/barres-horizontales';
import { CourbeMensuelle } from '../composants/courbe-mensuelle';
import { EtatChargement } from '../composants/etat-chargement';
import { Filtres } from '../composants/filtres';
import { ADRESSE_API } from '../configuration';
import { ServiceFournisseur, StockMensuel, UnitesGratuites } from '../modeles';
import { decimal, euros, nombre } from '../outils/format';
import { FiltresService } from '../services/filtres.service';

@Component({
  selector: 'app-achats-stock',
  imports: [BarresHorizontales, CourbeMensuelle, EtatChargement, Filtres],
  template: `
    <h1>Achats et stock</h1>

    <h2>Unités gratuites obtenues des laboratoires</h2>
    <app-etat-chargement [chargement]="unitesGratuites.isLoading()" [erreur]="unitesGratuites.error()" />
    <label>
      Année
      <select [value]="annee()" (change)="choisirAnnee($event)">
        @for (anneePossible of annees(); track anneePossible) {
          <option [value]="anneePossible">{{ anneePossible }}</option>
        }
      </select>
    </label>
    <p>Valeur totale : <strong>{{ euros(totalAnnee()) }}</strong> HT</p>
    <app-barres-horizontales [lignes]="lignesAnnee()" [format]="euros" />

    <h2>Service des fournisseurs</h2>
    @if (fournisseurs.value(); as liste) {
      <table>
        <thead>
          <tr><th>Fournisseur</th><th>Lignes reçues</th><th>En rupture</th><th>Partielles</th>
              <th>Taux de service</th><th>Délai moyen</th></tr>
        </thead>
        <tbody>
          @for (fournisseur of liste; track fournisseur.fournisseur) {
            <tr>
              <td>{{ fournisseur.fournisseur }}</td><td>{{ nombre(fournisseur.lignesRecues) }}</td>
              <td>{{ nombre(fournisseur.lignesEnRupture) }}</td><td>{{ nombre(fournisseur.lignesPartielles) }}</td>
              <td>{{ decimal(fournisseur.tauxServicePourcent) }} %</td><td>{{ decimal(fournisseur.delaiMoyenJours) }} j</td>
            </tr>
          }
        </tbody>
      </table>
    }

    <h2>Stock de fin de mois</h2>
    <app-filtres />
    @if (stock.value()) {
      <h3>Valeur du stock HT</h3>
      <app-courbe-mensuelle titre="Valeur du stock HT par mois" [points]="pointsValeurStock()" [format]="euros" />
      <h3>Couverture (jours de vente que le stock permet de tenir)</h3>
      <app-courbe-mensuelle titre="Couverture du stock en jours" [points]="pointsCouverture()" [format]="nombre" />
    }
  `,
})
export class AchatsStock {
  private readonly filtres = inject(FiltresService);
  protected readonly euros = euros;
  protected readonly nombre = nombre;
  protected readonly decimal = decimal;
  protected readonly annee = signal<number | null>(null);

  protected readonly unitesGratuites = httpResource<UnitesGratuites[]>(() => `${ADRESSE_API}/achats/unites-gratuites`);
  protected readonly fournisseurs = httpResource<ServiceFournisseur[]>(() => `${ADRESSE_API}/achats/fournisseurs`);
  protected readonly stock = httpResource<StockMensuel[]>(() => ({
    url: `${ADRESSE_API}/stock/mensuel`, params: this.filtres.parametres() }));

  protected readonly annees = computed(() =>
    [...new Set((this.unitesGratuites.value() ?? []).map((ligne) => ligne.annee))].sort((a, b) => b - a));
  // Par défaut : l'année la plus récente.
  private readonly anneeChoisie = computed(() => this.annee() ?? this.annees()[0] ?? null);
  private readonly lignesDeLAnnee = computed(() =>
    (this.unitesGratuites.value() ?? []).filter((ligne) => ligne.annee === this.anneeChoisie()));
  protected readonly totalAnnee = computed(() =>
    this.lignesDeLAnnee().reduce((total, ligne) => total + ligne.valeurUnitesGratuitesHt, 0));
  protected readonly lignesAnnee = computed(() => this.lignesDeLAnnee().map((ligne) => ({
    libelle: ligne.fournisseur, valeur: ligne.valeurUnitesGratuitesHt,
    detail: `${nombre(ligne.unitesGratuitesRecues)} unités, ${decimal(ligne.tauxGratuitePourcent)} % de gratuité` })));
  protected readonly pointsValeurStock = computed(() =>
    (this.stock.value() ?? []).map((ligne) => ({ mois: ligne.mois, valeur: ligne.valeurStockHt })));
  protected readonly pointsCouverture = computed(() =>
    (this.stock.value() ?? []).map((ligne) => ({ mois: ligne.mois, valeur: ligne.couvertureJoursMoyenne ?? 0 })));

  protected choisirAnnee(evenement: Event): void {
    this.annee.set(Number((evenement.target as HTMLSelectElement).value));
  }
}
