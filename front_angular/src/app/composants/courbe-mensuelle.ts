import { Component, computed, input } from '@angular/core';

import { nomDuMois } from '../outils/format';

export interface PointMensuel {
  mois: string;      // AAAA-MM
  valeur: number;
}

// Dimensions du dessin (en unités SVG ; le dessin s'adapte à la largeur de la page).
const LARGEUR = 800;
const HAUTEUR = 240;
const MARGE_GAUCHE = 70;
const MARGE_BAS = 30;
const MARGE_HAUT = 10;

/** Courbe d'une valeur par mois, en SVG, avec une info-bulle sur chaque point. Axe vertical à partir de zéro. */
@Component({
  selector: 'app-courbe-mensuelle',
  template: `
    <svg [attr.viewBox]="'0 0 ' + largeur + ' ' + hauteur" role="img" [attr.aria-label]="titre()">
      @for (graduation of lignesDeGrille(); track graduation.valeur) {
        <line class="grille" [attr.x1]="margeGauche" [attr.x2]="largeur" [attr.y1]="graduation.y" [attr.y2]="graduation.y" />
        <text class="axe" [attr.x]="margeGauche - 8" [attr.y]="graduation.y + 4" text-anchor="end">{{ format()(graduation.valeur) }}</text>
      }
      <polyline class="ligne" [attr.points]="trace()" />
      @for (point of positions(); track point.mois) {
        <circle class="point" [attr.cx]="point.x" [attr.cy]="point.y" r="4">
          <title>{{ point.libelle }} : {{ format()(point.valeur) }}</title>
        </circle>
        @if (point.afficherMois) {
          <text class="axe" [attr.x]="point.x" [attr.y]="hauteur - 8" text-anchor="middle">{{ point.libelle }}</text>
        }
      }
    </svg>
  `,
  styles: `
    svg { width: 100%; height: auto; }
    .grille { stroke: var(--bordure); stroke-width: 1; }
    .axe { fill: var(--texte-secondaire); font-size: 11px; }
    .ligne { fill: none; stroke: var(--serie-1); stroke-width: 2; }
    .point { fill: var(--serie-1); stroke: var(--fond); stroke-width: 2; }
    .point:hover { r: 7; }
  `,
})
export class CourbeMensuelle {
  readonly points = input.required<PointMensuel[]>();
  readonly titre = input('');
  readonly format = input<(valeur: number) => string>((valeur) => valeur.toLocaleString('fr-FR'));

  protected readonly largeur = LARGEUR;
  protected readonly hauteur = HAUTEUR;
  protected readonly margeGauche = MARGE_GAUCHE;

  /** Graduations « rondes » (0, 250 000, 500 000…) qui couvrent la plus grande valeur. */
  protected readonly graduations = computed(() => {
    const plusGrande = Math.max(1, ...this.points().map((point) => point.valeur));
    const pasBrut = plusGrande / 5;     // environ 5 graduations
    const puissanceDeDix = 10 ** Math.floor(Math.log10(pasBrut));
    const pas = [1, 2, 2.5, 5, 10].map((facteur) => facteur * puissanceDeDix).find((pasRond) => pasRond >= pasBrut)!;
    const nombreDePas = Math.ceil(plusGrande / pas);
    return Array.from({ length: nombreDePas + 1 }, (_inutile, rang) => rang * pas);
  });

  private readonly maximum = computed(() => this.graduations()[this.graduations().length - 1]);

  private y(valeur: number): number {
    return MARGE_HAUT + (HAUTEUR - MARGE_HAUT - MARGE_BAS) * (1 - valeur / this.maximum());
  }

  protected readonly positions = computed(() => {
    const points = this.points();
    const pas = points.length > 1 ? (LARGEUR - MARGE_GAUCHE - 20) / (points.length - 1) : 0;
    // On n'écrit qu'un mois sur trois sous l'axe, pour que les étiquettes ne se chevauchent pas.
    return points.map((point, rang) => ({
      ...point,
      x: MARGE_GAUCHE + 10 + rang * pas,
      y: this.y(point.valeur),
      libelle: nomDuMois(point.mois),
      afficherMois: rang % 3 === 0,
    }));
  });

  protected readonly trace = computed(() => this.positions().map((point) => `${point.x},${point.y}`).join(' '));

  protected readonly lignesDeGrille = computed(() => this.graduations().map((valeur) => ({ valeur, y: this.y(valeur) })));
}
