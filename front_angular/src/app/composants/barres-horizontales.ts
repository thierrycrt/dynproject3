import { Component, computed, input } from '@angular/core';

export interface LigneBarre {
  libelle: string;
  valeur: number;
  detail?: string;     // texte de l'info-bulle, en plus de la valeur
}

/**
 * Barres horizontales, de la plus grande à la plus petite.
 * Une seule couleur (une seule série) ; les barres partent de zéro ; info-bulle au survol.
 */
@Component({
  selector: 'app-barres-horizontales',
  template: `
    <div class="barres">
      @for (ligne of lignesTriees(); track ligne.libelle) {
        <div class="ligne" [title]="ligne.libelle + ' : ' + format()(ligne.valeur) + (ligne.detail ? ' — ' + ligne.detail : '')">
          <span class="libelle">{{ ligne.libelle }}</span>
          <span class="piste">
            <span class="barre" [style.width.%]="largeur(ligne.valeur)"></span>
          </span>
          <span class="valeur">{{ format()(ligne.valeur) }}</span>
        </div>
      }
    </div>
  `,
  styles: `
    .ligne { display: grid; grid-template-columns: 14rem 1fr 7rem; align-items: center; gap: .6rem; padding: 2px 0; }
    .ligne:hover { background: var(--survol); }
    .libelle { text-align: right; font-size: .85rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .piste { height: 14px; }
    .barre { display: block; height: 100%; background: var(--serie-1); border-radius: 0 4px 4px 0; min-width: 2px; }
    .valeur { font-size: .85rem; font-variant-numeric: tabular-nums; }
  `,
})
export class BarresHorizontales {
  readonly lignes = input.required<LigneBarre[]>();
  readonly format = input<(valeur: number) => string>((valeur) => valeur.toLocaleString('fr-FR'));

  protected readonly lignesTriees = computed(() => [...this.lignes()].sort((a, b) => b.valeur - a.valeur));
  private readonly maximum = computed(() => Math.max(0, ...this.lignes().map((ligne) => ligne.valeur)));

  protected largeur(valeur: number): number {
    return this.maximum() > 0 ? Math.max(0, (valeur / this.maximum()) * 100) : 0;
  }
}
