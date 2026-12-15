import { Component, inject } from '@angular/core';
import { Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';

import { CleApiService } from './services/cle-api.service';

/** Cadre de l'application : menu à gauche, page à droite. */
@Component({
  selector: 'app-root',
  imports: [RouterLink, RouterLinkActive, RouterOutlet],
  template: `
    <div class="cadre">
      <nav>
        <p class="nom">dynproject3<br /><small>parapharmacie</small></p>
        @if (serviceCle.cle()) {
          <a routerLink="/" routerLinkActive="actif" [routerLinkActiveOptions]="{ exact: true }">Vue d'ensemble</a>
          <a routerLink="/produits" routerLinkActive="actif">Produits (ABC)</a>
          <a routerLink="/saisonnalite" routerLinkActive="actif">Saisonnalité</a>
          <a routerLink="/mises-en-avant" routerLinkActive="actif">Têtes de gondole</a>
          <a routerLink="/achats-stock" routerLinkActive="actif">Achats et stock</a>
          <a routerLink="/qualite" routerLinkActive="actif">Qualité et phases</a>
          <button type="button" (click)="seDeconnecter()">Se déconnecter</button>
        }
      </nav>
      <main><router-outlet /></main>
    </div>
  `,
  styles: `
    .cadre { display: grid; grid-template-columns: 13rem 1fr; min-height: 100vh; }
    nav { display: flex; flex-direction: column; gap: .3rem; padding: 1rem; background: var(--fond-menu);
          border-right: 1px solid var(--bordure); }
    .nom { font-weight: 700; margin: 0 0 1rem; }
    .nom small { font-weight: 400; color: var(--texte-secondaire); }
    nav a { color: inherit; text-decoration: none; padding: .35rem .5rem; border-radius: 6px; }
    nav a:hover { background: var(--survol); }
    nav a.actif { background: var(--serie-1); color: #fff; }
    nav button { margin-top: auto; }
    main { padding: 1.5rem 2rem; max-width: 80rem; }
  `,
})
export class App {
  protected readonly serviceCle = inject(CleApiService);
  private readonly routeur = inject(Router);

  protected seDeconnecter(): void {
    this.serviceCle.effacer();
    this.routeur.navigate(['/connexion']);
  }
}
