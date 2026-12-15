import { inject } from '@angular/core';
import { CanActivateFn, Router, Routes } from '@angular/router';

import { AchatsStock } from './pages/achats-stock';
import { Connexion } from './pages/connexion';
import { MisesEnAvant } from './pages/mises-en-avant';
import { Produits } from './pages/produits';
import { Qualite } from './pages/qualite';
import { Saisonnalite } from './pages/saisonnalite';
import { VueEnsemble } from './pages/vue-ensemble';
import { CleApiService } from './services/cle-api.service';

/** Sans clé API, on est renvoyé vers l'écran de connexion. */
export const cleObligatoire: CanActivateFn = () =>
  inject(CleApiService).cle() ? true : inject(Router).createUrlTree(['/connexion']);

export const routes: Routes = [
  { path: 'connexion', component: Connexion, title: 'Connexion' },
  { path: '', component: VueEnsemble, canActivate: [cleObligatoire], title: "Vue d'ensemble" },
  { path: 'produits', component: Produits, canActivate: [cleObligatoire], title: 'Produits' },
  { path: 'saisonnalite', component: Saisonnalite, canActivate: [cleObligatoire], title: 'Saisonnalité' },
  { path: 'mises-en-avant', component: MisesEnAvant, canActivate: [cleObligatoire], title: 'Têtes de gondole' },
  { path: 'achats-stock', component: AchatsStock, canActivate: [cleObligatoire], title: 'Achats et stock' },
  { path: 'qualite', component: Qualite, canActivate: [cleObligatoire], title: 'Qualité' },
  { path: '**', redirectTo: '' },
];
