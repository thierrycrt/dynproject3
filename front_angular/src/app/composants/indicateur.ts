import { Component, input } from '@angular/core';

/** Une carte avec un titre et un grand chiffre. */
@Component({
  selector: 'app-indicateur',
  template: `
    <div class="carte" [title]="aide() ?? ''">
      <span class="titre">{{ titre() }}</span>
      <strong class="valeur">{{ valeur() }}</strong>
    </div>
  `,
  styles: `
    .carte { border: 1px solid var(--bordure); border-radius: 8px; padding: .8rem 1rem; min-width: 10rem; }
    .titre { display: block; color: var(--texte-secondaire); font-size: .85rem; }
    .valeur { display: block; font-size: 1.6rem; font-weight: 600; margin-top: .2rem; }
  `,
})
export class Indicateur {
  readonly titre = input.required<string>();
  readonly valeur = input.required<string>();
  readonly aide = input<string>();
}
