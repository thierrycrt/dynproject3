import { HttpClient } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';

import { ADRESSE_API } from '../configuration';
import { CleApiService } from '../services/cle-api.service';
import { messageErreur } from '../services/erreurs';

/** Saisie de la clé API. La clé est vérifiée auprès de l'API avant d'être gardée. */
@Component({
  selector: 'app-connexion',
  imports: [FormsModule],
  template: `
    <h1>Connexion à l'API</h1>
    <p>Colle ta clé API (voir <code>api/README.md</code>, section « Les clés API, pas à pas »).
       Une clé de <strong>lecture</strong> suffit pour ce front.</p>
    <form (ngSubmit)="verifier()">
      <label>
        Clé API
        <input type="password" name="cle" [(ngModel)]="cleSaisie" autocomplete="off" required minlength="16" />
      </label>
      <button type="submit" [disabled]="verification() || cleSaisie.length < 16">Se connecter</button>
    </form>
    @if (erreur()) {
      <p class="erreur" role="alert">{{ erreur() }}</p>
    }
    <p class="note">La clé reste dans cet onglet du navigateur et disparaît quand on le ferme.</p>
  `,
  styles: `
    form { display: flex; gap: .8rem; align-items: end; margin: 1rem 0; }
    input { width: 28rem; max-width: 100%; }
    .erreur { color: var(--erreur); }
    .note { color: var(--texte-secondaire); font-size: .85rem; }
  `,
})
export class Connexion {
  private readonly http = inject(HttpClient);
  private readonly serviceCle = inject(CleApiService);
  private readonly routeur = inject(Router);

  protected cleSaisie = '';
  protected readonly verification = signal(false);
  protected readonly erreur = signal<string | null>(null);

  protected verifier(): void {
    const cle = this.cleSaisie.trim();
    this.verification.set(true);
    this.erreur.set(null);
    // On essaie la clé sur une route de lecture avant de la garder.
    this.http.get(`${ADRESSE_API}/etat`, { headers: { 'X-API-Key': cle } }).subscribe({
      next: () => {
        this.serviceCle.enregistrer(cle);
        this.cleSaisie = '';
        this.routeur.navigate(['/']);
      },
      error: (erreur) => {
        this.erreur.set(erreur.status === 401 ? 'Clé refusée par l’API.' : messageErreur(erreur));
        this.verification.set(false);
      },
    });
  }
}
