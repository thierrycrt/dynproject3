import { Component, computed, input } from '@angular/core';

import { messageErreur } from '../services/erreurs';

/** Affiche « Chargement… » ou le message d'erreur d'un appel à l'API. */
@Component({
  selector: 'app-etat-chargement',
  template: `
    @if (erreur()) {
      <p class="erreur" role="alert">{{ message() }}</p>
    } @else if (chargement()) {
      <p class="chargement">Chargement…</p>
    }
  `,
  styles: `
    .erreur { color: var(--erreur); background: var(--fond-erreur); padding: .6rem .8rem; border-radius: 6px; }
    .chargement { color: var(--texte-secondaire); }
  `,
})
export class EtatChargement {
  readonly chargement = input(false);
  readonly erreur = input<unknown>(undefined);
  protected readonly message = computed(() => messageErreur(this.erreur()));
}
