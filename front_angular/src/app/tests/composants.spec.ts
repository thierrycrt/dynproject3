import { TestBed } from '@angular/core/testing';

import { BarresHorizontales } from '../composants/barres-horizontales';
import { CourbeMensuelle } from '../composants/courbe-mensuelle';

describe('composants graphiques', () => {
  it('trie les barres et fait partir la plus grande de 100 %', async () => {
    const montage = TestBed.createComponent(BarresHorizontales);
    montage.componentRef.setInput('lignes', [{ libelle: 'petit', valeur: 10 }, { libelle: 'grand', valeur: 40 }]);
    await montage.whenStable();
    const libelles = [...montage.nativeElement.querySelectorAll('.libelle')].map((element: Element) => element.textContent);
    expect(libelles).toEqual(['grand', 'petit']);
    expect(montage.nativeElement.querySelector('.barre').style.width).toBe('100%');
  });

  it('n’affiche pas de texte venant des données comme du HTML', async () => {
    const montage = TestBed.createComponent(BarresHorizontales);
    montage.componentRef.setInput('lignes', [{ libelle: '<img src=x onerror=alert(1)>', valeur: 1 }]);
    await montage.whenStable();
    expect(montage.nativeElement.querySelector('img')).toBeNull();
    expect(montage.nativeElement.textContent).toContain('<img src=x onerror=alert(1)>');
  });

  it('gradue la courbe avec des valeurs rondes à partir de zéro', async () => {
    const montage = TestBed.createComponent(CourbeMensuelle);
    montage.componentRef.setInput('points', [{ mois: '2025-01', valeur: 770010 }, { mois: '2025-02', valeur: 1004687 }]);
    await montage.whenStable();
    const graduations = [...montage.nativeElement.querySelectorAll('text.axe')]
      .map((element: Element) => element.textContent?.replace(/[  ]/g, ' ').trim());
    expect(graduations.slice(0, 5)).toEqual(['0', '250 000', '500 000', '750 000', '1 000 000']);
    expect(montage.nativeElement.querySelectorAll('circle title').length).toBe(2);
  });
});
