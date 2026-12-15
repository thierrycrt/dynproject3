// Mise en forme des nombres, à la française.

const formatEntier = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 0 });
const formatDeuxDecimales = new Intl.NumberFormat('fr-FR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** 1234567.8 -> « 1 234 568 € » */
export function euros(valeur: number | null | undefined): string {
  return valeur == null ? '—' : `${formatEntier.format(valeur)} €`;
}

/** 20870751 -> « 20,9 M€ » ; sous un million, le montant complet : « 348 948 € » */
export function millionsEuros(valeur: number | null | undefined): string {
  if (valeur == null) {
    return '—';
  }
  if (Math.abs(valeur) < 1_000_000) {
    return euros(valeur);
  }
  return `${(valeur / 1_000_000).toLocaleString('fr-FR', { maximumFractionDigits: 1 })} M€`;
}

/** 30.512 -> « 30,51 € » */
export function eurosCentimes(valeur: number | null | undefined): string {
  return valeur == null ? '—' : `${formatDeuxDecimales.format(valeur)} €`;
}

/** 1234567 -> « 1 234 567 » */
export function nombre(valeur: number | null | undefined): string {
  return valeur == null ? '—' : formatEntier.format(valeur);
}

/** 0.467 -> « 46,7 % » */
export function pourcentage(valeur: number | null | undefined): string {
  return valeur == null ? '—' : `${(valeur * 100).toLocaleString('fr-FR', { maximumFractionDigits: 1 })} %`;
}

/** 1.8 -> « ×1,80 » */
export function multiplicateur(valeur: number | null | undefined): string {
  return valeur == null ? '—' : `×${formatDeuxDecimales.format(valeur)}`;
}

/** « 2025-03 » -> « mars 2025 » */
export function nomDuMois(mois: string): string {
  const [annee, numero] = mois.split('-').map(Number);
  return new Date(annee, numero - 1, 1).toLocaleDateString('fr-FR', { month: 'short', year: 'numeric' });
}

/** 97.19 -> « 97,2 » (nombre de décimales choisi) */
export function decimal(valeur: number | null | undefined, decimales = 1): string {
  return valeur == null ? '—' : valeur.toLocaleString('fr-FR', { minimumFractionDigits: decimales, maximumFractionDigits: decimales });
}
