import { SlicePipe } from '@angular/common';
import { httpResource } from '@angular/common/http';
import { Component, computed } from '@angular/core';

import { EtatChargement } from '../composants/etat-chargement';
import { Indicateur } from '../composants/indicateur';
import { ADRESSE_API } from '../configuration';
import { EtatPhase, Execution, Qualite as ModeleQualite } from '../modeles';
import { nombre } from '../outils/format';

/** Qualité des données (phase 1), état des phases et dernières exécutions. */
@Component({
  selector: 'app-qualite',
  // SlicePipe raccourcit les dates : AAAA-MM-JJTHH:MM.
  imports: [EtatChargement, Indicateur, SlicePipe],
  template: `
    <h1>Qualité des données et état des phases</h1>

    <h2>État des phases</h2>
    <app-etat-chargement [chargement]="etat.isLoading()" [erreur]="etat.error()" />
    <table>
      <thead><tr><th>Phase</th><th>Nom</th><th>Résultat</th><th>Date</th></tr></thead>
      <tbody>
        @for (phase of etat.value() ?? []; track phase.phase) {
          <tr>
            <td>{{ phase.phase }}</td><td>{{ phase.nom }}</td>
            <td>{{ phase.disponible ? '✓ disponible' : '✗ absent' }}</td>
            <td>{{ phase.dateResultat ? (phase.dateResultat | slice: 0 : 16) : '—' }}</td>
          </tr>
        }
      </tbody>
    </table>

    <h2>Contrôles de la phase 1</h2>
    <app-etat-chargement [chargement]="qualite.isLoading()" [erreur]="qualite.error()" />
    @if (qualite.value(); as valeurs) {
      <div class="cartes">
        <app-indicateur titre="Lignes lues" [valeur]="nombre(totaux().lues)" />
        <app-indicateur titre="En quarantaine" [valeur]="nombre(totaux().rejetees)" />
        <app-indicateur titre="Isolées (retours)" [valeur]="nombre(totaux().isolees)" />
        <app-indicateur titre="Valeurs corrigées" [valeur]="nombre(totaux().corrigees)" />
      </div>
      <h3>Par règle</h3>
      <table>
        <thead><tr><th>Table</th><th>Statut</th><th>Règle</th><th>Lignes</th><th>Explication</th></tr></thead>
        <tbody>
          @for (regle of valeurs.parRegle; track regle.table + regle.regle) {
            <tr><td>{{ regle.table }}</td><td>{{ regle.statut }}</td><td>{{ regle.regle }}</td>
                <td>{{ nombre(regle.nombreLignes) }}</td><td>{{ regle.explication }}</td></tr>
          }
        </tbody>
      </table>
    }

    <h2>Dernières exécutions</h2>
    <table>
      <thead><tr><th>Identifiant</th><th>Action</th><th>Par</th><th>Statut</th><th>Début</th><th>Durée</th></tr></thead>
      <tbody>
        @for (execution of executions.value() ?? []; track execution.identifiant) {
          <tr>
            <td>{{ execution.identifiant }}</td><td>{{ execution.action }}</td><td>{{ execution.utilisateur }}</td>
            <td [title]="execution.messageErreur ?? ''">{{ execution.statut }}</td>
            <td>{{ execution.debut | slice: 0 : 16 }}</td><td>{{ execution.dureeSecondes ?? '—' }} s</td>
          </tr>
        } @empty {
          <tr><td colspan="6">Aucune exécution lancée par l'API.</td></tr>
        }
      </tbody>
    </table>
  `,
  styles: `.cartes { display: flex; flex-wrap: wrap; gap: 1rem; margin: 1rem 0; }`,
})
export class Qualite {
  protected readonly nombre = nombre;
  protected readonly etat = httpResource<EtatPhase[]>(() => `${ADRESSE_API}/etat`);
  protected readonly qualite = httpResource<ModeleQualite>(() => `${ADRESSE_API}/qualite`);
  protected readonly executions = httpResource<Execution[]>(() => `${ADRESSE_API}/executions`);

  protected readonly totaux = computed(() => {
    const tables = this.qualite.value()?.parTable ?? [];
    const somme = (choisir: (table: (typeof tables)[number]) => number) =>
      tables.reduce((total, table) => total + choisir(table), 0);
    return {
      lues: somme((table) => table.lignesLues),
      rejetees: somme((table) => table.lignesRejetees),
      isolees: somme((table) => table.lignesIsolees),
      corrigees: somme((table) => table.valeursCorrigees),
    };
  });
}
