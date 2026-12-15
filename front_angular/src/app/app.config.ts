import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { ApplicationConfig, provideBrowserGlobalErrorListeners } from '@angular/core';
import { provideRouter } from '@angular/router';

import { routes } from './app.routes';
import { intercepteurCleApi } from './services/intercepteur-cle-api';

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    provideRouter(routes),
    // Chaque appel HTTP passe par l'intercepteur qui ajoute la clé API.
    provideHttpClient(withInterceptors([intercepteurCleApi])),
  ],
};
