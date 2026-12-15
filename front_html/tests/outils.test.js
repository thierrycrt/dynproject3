// Tests des fonctions sans page (mise en forme, graduations, couleurs).
// Lancement, si Node.js est installé : node --test front_html/tests/outils.test.js
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { decimal, euros, millionsEuros, multiplicateur, nombre, pourcentage } from '../js/format.js';
import { couleurIndice, graduationsRondes } from '../js/graphiques.js';

// Les espaces des nombres français sont insécables : on les remplace pour comparer.
const sansEspaceSpecial = (texte) => texte.replace(/[  ]/g, ' ');

test('montants en euros', () => {
  assert.equal(sansEspaceSpecial(euros(1234567.8)), '1 234 568 €');
  assert.equal(sansEspaceSpecial(millionsEuros(20870751)), '20,9 M€');
  assert.equal(sansEspaceSpecial(millionsEuros(348948)), '348 948 €');
  assert.equal(euros(null), '—');
});

test('nombres, pourcentages, effets', () => {
  assert.equal(sansEspaceSpecial(nombre(683963)), '683 963');
  assert.equal(sansEspaceSpecial(pourcentage(0.467)), '46,7 %');
  assert.equal(multiplicateur(1.8), '×1,80');
  assert.equal(decimal(97.19), '97,2');
});

test('graduations rondes à partir de zéro', () => {
  assert.deepEqual(graduationsRondes(1004687), [0, 250000, 500000, 750000, 1000000, 1250000]);
  assert.deepEqual(graduationsRondes(28), [0, 10, 20, 30]);
});

test('couleurs de la saisonnalité', () => {
  assert.equal(couleurIndice(1), 'rgb(239, 239, 239)');
  assert.equal(couleurIndice(2), 'rgb(198, 47, 48)');
  assert.equal(couleurIndice(0), 'rgb(27, 100, 190)');
});
