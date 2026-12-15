import { httpResource } from '@angular/common/http';
import { Component, computed } from '@angular/core';

import { EtatChargement } from '../composants/etat-chargement';
import { ADRESSE_API } from '../configuration';
import { IndiceSaisonnier } from '../modeles';
import { decimal } from '../outils/format';

const NOMS_MOIS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.'];

/**
 * Couleur d'un indice saisonnier : bleu sous la moyenne, gris à 1 (mois moyen), rouge au-dessus.
 * Échelle divergente bleu ↔ rouge, avec un gris neutre au milieu.
 */
export function couleurIndice(indice: number): string {
  const bleu = [27, 100, 190];
  const gris = [239, 239, 239];
  const rouge = [198, 47, 48];
  const vers = indice < 1 ? bleu : rouge;
  // 0 -> bleu plein ; 1 -> gris ; 2 et plus -> rouge plein.
  const part = Math.min(1, Math.abs(indice - 1));
  const melange = gris.map((composante, rang) => Math.round(composante + (vers[rang] - composante) * part));
  return `rgb(${melange.join(', ')})`;
}

@Component({
  selector: 'app-saisonnalite',
  imports: [EtatChargement],
  template: `
    <h1>Saisonnalité des catégories</h1>
    <p>Indice 1 = mois moyen ; 2 = mois deux fois plus fort ; 0,5 = deux fois plus faible.
       Rouge = au-dessus de la moyenne, bleu = en dessous. Toutes pharmacies réelles confondues.</p>
    <app-etat-chargement [chargement]="indices.isLoading()" [erreur]="indices.error()" />
    @if (lignes().length) {
      <table class="carte-chaleur">
        <thead>
          <tr><th>Catégorie</th>@for (mois of nomsMois; track mois) {<th>{{ mois }}</th>}</tr>
        </thead>
        <tbody>
          @for (ligne of lignes(); track ligne.categorie) {
            <tr>
              <th scope="row">{{ ligne.categorie }}</th>
              @for (indice of ligne.indices; track $index) {
                <td [style.background]="couleur(indice)" [class.fonce]="indice > 1.6 || indice < 0.4"
                    [title]="ligne.categorie + ', ' + nomsMois[$index] + ' : ' + decimal(indice, 2)">
                  {{ decimal(indice, 1) }}
                </td>
              }
            </tr>
          }
        </tbody>
      </table>
    }
  `,
  styles: `
    .carte-chaleur td { text-align: center; font-size: .8rem; min-width: 3rem; border: 2px solid var(--fond); }
    .carte-chaleur td.fonce { color: #fff; }
    .carte-chaleur th[scope=row] { text-align: right; font-weight: normal; }
  `,
})
export class Saisonnalite {
  protected readonly nomsMois = NOMS_MOIS;
  protected readonly couleur = couleurIndice;
  protected readonly decimal = decimal;
  protected readonly indices = httpResource<IndiceSaisonnier[]>(() => `${ADRESSE_API}/saisonnalite`);

  /** Une ligne par catégorie, avec ses 12 indices de janvier à décembre. */
  protected readonly lignes = computed(() => {
    const parCategorie = new Map<string, number[]>();
    for (const indice of this.indices.value() ?? []) {
      const indicesCategorie = parCategorie.get(indice.categorie) ?? new Array(12).fill(1);
      indicesCategorie[indice.numeroMois - 1] = indice.indiceSaisonnier;
      parCategorie.set(indice.categorie, indicesCategorie);
    }
    return [...parCategorie.entries()].map(([categorie, indices]) => ({ categorie, indices }));
  });
}
