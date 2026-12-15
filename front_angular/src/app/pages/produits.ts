import { httpResource } from '@angular/common/http';
import { Component, computed, signal } from '@angular/core';

import { EtatChargement } from '../composants/etat-chargement';
import { ADRESSE_API } from '../configuration';
import { Page, Pharmacie, ProduitAbc } from '../modeles';
import { euros, nombre } from '../outils/format';

const TAILLE_PAGE = 25;

/** Classement ABC des produits d'une pharmacie, page par page. */
@Component({
  selector: 'app-produits',
  imports: [EtatChargement],
  template: `
    <h1>Produits — classement ABC</h1>
    <p>Sur les 12 derniers mois : les produits <strong>A</strong> font 80 % du chiffre d'affaires,
       les <strong>B</strong> les 15 % suivants, les <strong>C</strong> les 5 % restants.</p>
    <div class="choix">
      <label>
        Pharmacie
        <select [value]="pharmacie()" (change)="choisirPharmacie($event)">
          @for (pharmacie of pharmacies.value() ?? []; track pharmacie.codePharmacie) {
            <option [value]="pharmacie.codePharmacie">{{ pharmacie.codePharmacie }} — {{ pharmacie.ville }}</option>
          }
        </select>
      </label>
      <label>
        Classe
        <select [value]="classe()" (change)="choisirClasse($event)">
          <option value="">toutes</option>
          <option value="A">A</option>
          <option value="B">B</option>
          <option value="C">C</option>
        </select>
      </label>
    </div>
    <app-etat-chargement [chargement]="produits.isLoading()" [erreur]="produits.error()" />
    @if (produits.value(); as resultat) {
      <table>
        <thead>
          <tr><th>Rang</th><th>Produit</th><th>Catégorie</th><th>Classe</th><th>Quantité 12 mois</th><th>CA HT 12 mois</th></tr>
        </thead>
        <tbody>
          @for (produit of resultat.elements; track produit.codeProduit) {
            <tr>
              <td>{{ produit.rang }}</td><td>{{ produit.libelle }}</td><td>{{ produit.categorie }}</td>
              <td>{{ produit.classeAbc }}</td><td>{{ nombre(produit.quantiteVendue12Mois) }}</td>
              <td>{{ euros(produit.chiffreAffairesHt12Mois) }}</td>
            </tr>
          }
        </tbody>
      </table>
      <div class="pagination">
        <button type="button" [disabled]="page() === 1" (click)="page.set(page() - 1)">Précédente</button>
        <span>Page {{ page() }} sur {{ nombreDePages() }} ({{ nombre(resultat.total) }} produits)</span>
        <button type="button" [disabled]="page() >= nombreDePages()" (click)="page.set(page() + 1)">Suivante</button>
      </div>
    }
  `,
  styles: `
    .choix { display: flex; gap: 1rem; margin: 1rem 0; }
    .pagination { display: flex; gap: 1rem; align-items: center; margin-top: .8rem; }
  `,
})
export class Produits {
  protected readonly euros = euros;
  protected readonly nombre = nombre;
  protected readonly pharmacie = signal('PH0001');
  protected readonly classe = signal('');
  protected readonly page = signal(1);

  protected readonly pharmacies = httpResource<Pharmacie[]>(() => `${ADRESSE_API}/pharmacies`);
  protected readonly produits = httpResource<Page<ProduitAbc>>(() => ({
    // encodeURIComponent : le code est placé dans l'adresse, on le protège.
    url: `${ADRESSE_API}/produits/abc/${encodeURIComponent(this.pharmacie())}`,
    params: { page: this.page(), taillePage: TAILLE_PAGE, ...(this.classe() ? { classe: this.classe() } : {}) },
  }));
  protected readonly nombreDePages = computed(() =>
    Math.max(1, Math.ceil((this.produits.value()?.total ?? 0) / TAILLE_PAGE)));

  protected choisirPharmacie(evenement: Event): void {
    this.pharmacie.set((evenement.target as HTMLSelectElement).value);
    this.page.set(1);
  }

  protected choisirClasse(evenement: Event): void {
    this.classe.set((evenement.target as HTMLSelectElement).value);
    this.page.set(1);
  }
}
