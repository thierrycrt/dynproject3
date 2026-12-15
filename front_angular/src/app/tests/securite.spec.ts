import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';

import { cleObligatoire } from '../app.routes';
import { ADRESSE_API } from '../configuration';
import { CleApiService } from '../services/cle-api.service';
import { intercepteurCleApi } from '../services/intercepteur-cle-api';

describe("clé API et sécurité", () => {
  let http: HttpClient;
  let controleur: HttpTestingController;
  let serviceCle: CleApiService;

  beforeEach(() => {
    sessionStorage.clear();
    TestBed.configureTestingModule({
      providers: [provideRouter([]), provideHttpClient(withInterceptors([intercepteurCleApi])),
                  provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpClient);
    controleur = TestBed.inject(HttpTestingController);
    serviceCle = TestBed.inject(CleApiService);
    serviceCle.enregistrer('cle-de-test-1234567890');
  });

  afterEach(() => controleur.verify());

  it("ajoute la clé aux appels vers l'API", () => {
    http.get(`${ADRESSE_API}/pharmacies`).subscribe();
    const requete = controleur.expectOne(`${ADRESSE_API}/pharmacies`);
    expect(requete.request.headers.get('X-API-Key')).toBe('cle-de-test-1234567890');
    requete.flush([]);
  });

  it("n'envoie jamais la clé à un autre site", () => {
    http.get('https://autre-site.example/donnees').subscribe();
    const requete = controleur.expectOne('https://autre-site.example/donnees');
    expect(requete.request.headers.has('X-API-Key')).toBe(false);
    requete.flush({});
  });

  it('efface la clé et retourne à la connexion si l’API la refuse (401)', () => {
    const routeur = TestBed.inject(Router);
    const navigation = vi.spyOn(routeur, 'navigate').mockResolvedValue(true);
    http.get(`${ADRESSE_API}/etat`).subscribe({ error: () => undefined });
    controleur.expectOne(`${ADRESSE_API}/etat`).flush({ detail: 'refusée' }, { status: 401, statusText: 'Unauthorized' });
    expect(serviceCle.cle()).toBeNull();
    expect(sessionStorage.length).toBe(0);
    expect(navigation).toHaveBeenCalledWith(['/connexion']);
  });

  it('bloque les pages sans clé', () => {
    serviceCle.effacer();
    const resultat = TestBed.runInInjectionContext(() => cleObligatoire({} as never, {} as never));
    expect(String(resultat)).toBe('/connexion');
  });

  it('garde la clé seulement dans l’onglet (sessionStorage), jamais dans localStorage', () => {
    expect(sessionStorage.getItem('dynproject3-cle-api')).toBe('cle-de-test-1234567890');
    expect(localStorage.getItem('dynproject3-cle-api')).toBeNull();
  });
});
