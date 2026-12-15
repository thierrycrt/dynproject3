import { httpResource } from '@angular/common/http';
import { Component, computed } from '@angular/core';

import { BarresHorizontales } from '../composants/barres-horizontales';
import { EtatChargement } from '../composants/etat-chargement';
import { Indicateur } from '../composants/indicateur';
import { ADRESSE_API } from '../configuration';
import { EffetMisesEnAvant } from '../modeles';
import { multiplicateur, nombre } from '../outils/format';

const NOMS_EXPOSITIONS: Record<string, string> = {
  TETE_DE_GONDOLE: 'Tête de gondole',
  VITRINE_SEULE: 'Vitrine seule',
  VITRINE_ET_TETE_DE_GONDOLE: 'Vitrine + tête de gondole',
};

@Component({
  selector: 'app-mises-en-avant',
  imports: [BarresHorizontales, EtatChargement, Indicateur],
  template: `
    <h1>Têtes de gondole et vitrines</h1>
    <p>Les tickets ne disent pas si un produit était mis en avant. L'effet est <strong>estimé</strong> :
       ventes pendant la mise en avant, comparées à celles d'avant, corrigées par l'évolution du même produit
       dans les pharmacies qui ne le mettent pas en avant. <strong>Effet ×1,8 = +80 % de ventes.</strong></p>
    <app-etat-chargement [chargement]="effet.isLoading()" [erreur]="effet.error()" />
    @if (effet.value(); as valeurs) {
      <div class="cartes">
        @for (exposition of valeurs.parExposition; track exposition.exposition) {
          <app-indicateur [titre]="nomExposition(exposition.exposition)" [valeur]="multiplicateur(exposition.effetMoyen)"
                          [aide]="nombre(exposition.nombreDiffusions) + ' diffusions, ' +
                                  nombre(exposition.ventesSupplementaires) + ' unités vendues en plus'" />
        }
      </div>
      <h2>Hausse des ventes en tête de gondole, par catégorie</h2>
      <app-barres-horizontales [lignes]="hausseParCategorie()" [format]="enPourcentage" />
    }
  `,
  styles: `.cartes { display: flex; flex-wrap: wrap; gap: 1rem; margin: 1rem 0; }`,
})
export class MisesEnAvant {
  protected readonly multiplicateur = multiplicateur;
  protected readonly nombre = nombre;
  protected readonly enPourcentage = (valeur: number) => `+${Math.round(valeur)} %`;
  protected readonly effet = httpResource<EffetMisesEnAvant>(() => `${ADRESSE_API}/mises-en-avant/effet`);

  protected nomExposition(code: string): string {
    return NOMS_EXPOSITIONS[code] ?? code;
  }

  /** Effet ×1,8 -> barre de +80 % (les barres partent de zéro). */
  protected readonly hausseParCategorie = computed(() =>
    (this.effet.value()?.tetesDeGondoleParCategorie ?? []).map((ligne) => ({
      libelle: ligne.categorie,
      valeur: ((ligne.effetMoyen ?? 1) - 1) * 100,
      detail: `${multiplicateur(ligne.effetMoyen)}, ${nombre(ligne.nombreDiffusions)} diffusions`,
    })));
}
