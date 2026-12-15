import { couleurIndice } from '../pages/saisonnalite';
import { decimal, euros, millionsEuros, multiplicateur, nombre, nomDuMois, pourcentage } from '../outils/format';

// Les espaces des nombres français sont des espaces insécables : on les remplace pour comparer.
const sansEspaceSpecial = (texte: string) => texte.replace(/[  ]/g, ' ');

describe('mise en forme à la française', () => {
  it('écrit les montants en euros', () => {
    expect(sansEspaceSpecial(euros(1234567.8))).toBe('1 234 568 €');
    expect(sansEspaceSpecial(millionsEuros(20870751))).toBe('20,9 M€');
    expect(sansEspaceSpecial(millionsEuros(348948))).toBe('348 948 €');
    expect(euros(null)).toBe('—');
  });

  it('écrit les nombres, pourcentages et effets', () => {
    expect(sansEspaceSpecial(nombre(683963))).toBe('683 963');
    expect(sansEspaceSpecial(pourcentage(0.467))).toBe('46,7 %');
    expect(multiplicateur(1.8)).toBe('×1,80');
    expect(decimal(97.19)).toBe('97,2');
  });

  it('nomme les mois', () => {
    expect(nomDuMois('2025-03')).toContain('2025');
  });
});

describe('couleurs de la saisonnalité', () => {
  it('gris au mois moyen, rouge au-dessus, bleu en dessous', () => {
    expect(couleurIndice(1)).toBe('rgb(239, 239, 239)');
    expect(couleurIndice(2)).toBe('rgb(198, 47, 48)');
    expect(couleurIndice(0)).toBe('rgb(27, 100, 190)');
  });
});
