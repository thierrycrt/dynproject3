"""Étape 2 : contrôle des lignes brutes, table par table.

Pour chaque table :
  1. On prépare une table de travail : texte nettoyé (espaces, apostrophes) et valeurs converties
     dans leur type (nombre, date...). Une conversion impossible donne une valeur vide.
  2. On applique les règles dans l'ordre (voir regles.py). La première règle en échec donne le motif.
  3. Les lignes valides vont dans la table finale. Les autres vont en quarantaine avec leur motif.
  4. Chaque valeur de texte modifiée est notée dans le journal des corrections.
La copie brute n'est jamais modifiée.
"""
from __future__ import annotations

import datetime as dt

import duckdb

from .brut import colonnes_attendues, nom_table_brute
from .regles import ConfigurationTable, Regle

# Fonctions SQL de nettoyage, créées dans la base.
MACROS = [
    # Nettoyage sans perte de sens : espaces insécables, espaces multiples, apostrophe typographique.
    """CREATE OR REPLACE MACRO nettoyer(texte) AS
       nullif(trim(regexp_replace(replace(replace(texte, chr(160), ' '), '’', ''''), '\\s+', ' ', 'g')), '')""",
    # Normalisation pour comparer deux textes : sans accents, sans casse, sans ponctuation.
    # « Crème  Hydratante » et « creme-hydratante » donnent tous deux « creme hydratante ».
    """CREATE OR REPLACE MACRO normaliser(texte) AS
       trim(regexp_replace(lower(strip_accents(coalesce(texte, ''))), '[^a-z0-9]+', ' ', 'g'))""",
]


def creer_macros(connexion: duckdb.DuckDBPyConnection) -> None:
    for macro in MACROS:
        connexion.execute(macro)


def _types_et_obligations(connexion, table: str) -> list[tuple[str, str, bool]]:
    schema, nom = table.split(".") if "." in table else ("main", table)
    return connexion.execute(
        "SELECT column_name, data_type, is_nullable = 'NO' FROM information_schema.columns "
        "WHERE table_schema = ? AND table_name = ? ORDER BY ordinal_position", [schema, nom]).fetchall()


def _cle_primaire(connexion, table: str) -> list[str]:
    schema, nom = table.split(".") if "." in table else ("main", table)
    resultats = connexion.execute(
        "SELECT constraint_column_names FROM duckdb_constraints() "
        "WHERE schema_name = ? AND table_name = ? AND constraint_type = 'PRIMARY KEY'", [schema, nom]).fetchall()
    return list(resultats[0][0]) if resultats else []


def _conversion(colonne: str, type_sql: str) -> str:
    """Expression SQL qui convertit le texte brut nettoyé dans le type de la colonne finale."""
    texte = f'nettoyer(brute."{colonne}")'
    if type_sql == "VARCHAR":
        return texte
    if type_sql.startswith("DECIMAL") or type_sql in ("DOUBLE", "FLOAT"):
        return f"TRY_CAST(replace({texte}, ',', '.') AS {type_sql})"
    if type_sql == "DATE":
        # Accepte aussi le format français JJ/MM/AAAA.
        return f"coalesce(TRY_CAST({texte} AS DATE), CAST(TRY_STRPTIME({texte}, '%d/%m/%Y') AS DATE))"
    return f"TRY_CAST({texte} AS {type_sql})"


class Controleur:
    def __init__(self, connexion: duckdb.DuckDBPyConnection, date_extraction: dt.date, journal=print):
        self.connexion = connexion
        self.parametres = {"date_extraction": date_extraction}
        self.controle_le = dt.datetime.now().replace(microsecond=0)
        self.journal = journal

    # ------------------------------------------------------------------ outils
    def _marquer(self, code: str, famille: str, motif: str, condition: str) -> None:
        """Met en erreur les lignes encore valides qui vérifient la condition."""
        sql = (f"UPDATE travail AS ligne SET code_regle = ?, famille = ?, motif = ? "
               f"WHERE ligne.code_regle IS NULL AND ({condition})")
        if "$date_extraction" in condition:
            sql = sql.replace("$date_extraction", "CAST(? AS DATE)")
            self.connexion.execute(sql, [code, famille, motif, self.parametres["date_extraction"]])
        else:
            self.connexion.execute(sql, [code, famille, motif])

    def _marquer_doublons(self, code: str, motif: str, cle_sql: list[str], filtre: str = "TRUE") -> None:
        """Garde la première ligne (ordre du fichier) de chaque groupe de même clé ; les suivantes sont des doublons."""
        partition = ", ".join(cle_sql)
        self.connexion.execute(f"""
            UPDATE travail SET code_regle = ?, famille = 'DOUBLON', motif = ?
            FROM (SELECT _numero, row_number() OVER (PARTITION BY {partition} ORDER BY _fichier, _ligne) AS rang
                  FROM travail AS ligne WHERE code_regle IS NULL AND {filtre}) AS groupes
            WHERE travail._numero = groupes._numero AND groupes.rang > 1""", [code, motif])

    # ------------------------------------------------------------------ une table
    def controler_table(self, configuration: ConfigurationTable) -> dict[str, int]:
        table = configuration.table
        colonnes = _types_et_obligations(self.connexion, table)
        noms = [nom for nom, _, _ in colonnes]
        cle_primaire = _cle_primaire(self.connexion, table)
        colonnes_cle = cle_primaire or noms[:4]
        source = nom_table_brute(table)

        # 1. Table de travail : une colonne « brute_x » (texte nettoyé) et une colonne « x » (convertie).
        selection = ", ".join([f'nettoyer(brute."{nom}") AS "brute_{nom}"' for nom in noms]
                              + [f'{_conversion(nom, type_sql)} AS "{nom}"' for nom, type_sql, _ in colonnes])
        self.connexion.execute(f"""
            CREATE OR REPLACE TEMP TABLE travail AS
            SELECT row_number() OVER (ORDER BY _fichier, _ligne) AS _numero, _fichier, _ligne, {selection},
                   CAST(NULL AS VARCHAR) AS code_regle, CAST(NULL AS VARCHAR) AS famille, CAST(NULL AS VARCHAR) AS motif
            FROM {source} AS brute""")

        # 2. Doublon exact : toutes les valeurs identiques.
        if configuration.controle_doublons:
            self._marquer_doublons("DOUBLON_EXACT", "ligne présente deux fois à l'identique",
                                   [f'"brute_{nom}"' for nom in noms])

        # 3. Contrôles techniques.
        for nom, type_sql, obligatoire in colonnes:
            if obligatoire:
                self._marquer("CHAMP_OBLIGATOIRE_VIDE", "TECHNIQUE", f"champ obligatoire vide : {nom}",
                              f'ligne."brute_{nom}" IS NULL')
            if type_sql != "VARCHAR":
                self._marquer("FORMAT_INVALIDE", "TECHNIQUE", f"format invalide ({type_sql}) : {nom}",
                              f'ligne."brute_{nom}" IS NOT NULL AND ligne."{nom}" IS NULL')
        for regle in configuration.regles_techniques:
            self._appliquer(regle)

        # 4. Doublons : d'abord l'identifiant (clé primaire), puis les identifiants métier, puis le texte normalisé.
        if configuration.controle_doublons:
            if cle_primaire:
                self._marquer_doublons("DOUBLON_IDENTIFIANT", f"identifiant déjà présent ({', '.join(cle_primaire)})",
                                       [f'"{nom}"' for nom in cle_primaire])
            for identifiant in configuration.identifiants_metier:
                filtre = " AND ".join(f'"{nom}" IS NOT NULL' for nom in identifiant)
                self._marquer_doublons("DOUBLON_IDENTIFIANT_METIER", f"identifiant métier déjà présent ({', '.join(identifiant)})",
                                       [f'"{nom}"' for nom in identifiant], filtre)
            if configuration.cle_texte:
                self._marquer_doublons("DOUBLON_TEXTE_NORMALISE", "même texte après normalisation (accents, casse, espaces)",
                                       [configuration.cle_texte])

        # 5. Harmonisation : chaque variante d'écriture reprend l'écriture la plus fréquente.
        for nom in configuration.colonnes_harmonisees:
            self.connexion.execute(f"""
                UPDATE travail SET "{nom}" = reference.ecriture
                FROM (SELECT normaliser("{nom}") AS cle, mode("{nom}") AS ecriture
                      FROM travail WHERE code_regle IS NULL GROUP BY cle) AS reference
                WHERE normaliser(travail."{nom}") = reference.cle AND travail."{nom}" <> reference.ecriture""")

        # 6 et 7. Règles métier puis références vers les autres tables (déjà contrôlées).
        for regle in configuration.regles_metier + configuration.references:
            self._appliquer(regle)

        # 8. Répartition : lignes valides -> table finale ; les autres -> quarantaine.
        liste = ", ".join(f'"{nom}"' for nom in noms)
        self.connexion.execute(f"INSERT INTO {table} SELECT {liste} FROM travail WHERE code_regle IS NULL ORDER BY _numero")
        cle_sql = " || '|' || ".join(f"coalesce(brute.\"{nom}\", '')" for nom in colonnes_cle)
        contenu = " || ';' || ".join(f"coalesce(brute.\"{nom}\", '')" for nom in noms)
        self.connexion.execute(f"""
            INSERT INTO quarantaine
            SELECT ?, travail._fichier, travail._ligne, {cle_sql}, travail.famille, travail.code_regle, travail.motif,
                   {contenu}, ?
            FROM travail JOIN {source} AS brute USING (_fichier, _ligne)
            WHERE travail.code_regle IS NOT NULL""", [table, self.controle_le])

        # 9. Journal des corrections de texte sur les lignes acceptées.
        for nom, type_sql, _ in colonnes:
            if type_sql != "VARCHAR":
                continue
            self.connexion.execute(f"""
                INSERT INTO journal_corrections
                SELECT ?, travail._fichier, travail._ligne, {cle_sql}, ?, brute."{nom}", travail."{nom}",
                       CASE WHEN nettoyer(brute."{nom}") IS NOT DISTINCT FROM travail."{nom}"
                            THEN 'NETTOYAGE_ESPACES_ET_SIGNES' ELSE 'HARMONISATION_ECRITURE' END
                FROM travail JOIN {source} AS brute USING (_fichier, _ligne)
                WHERE travail.code_regle IS NULL
                  AND coalesce(brute."{nom}", '') IS DISTINCT FROM coalesce(travail."{nom}", '')""", [table, nom])

        bilan = dict(self.connexion.execute(
            "SELECT 'acceptees', count(*) FILTER (WHERE code_regle IS NULL) FROM travail "
            "UNION ALL SELECT 'rejetees', count(*) FILTER (WHERE code_regle IS NOT NULL) FROM travail").fetchall())
        self.connexion.execute("DROP TABLE travail")
        return bilan

    def _appliquer(self, regle: Regle) -> None:
        self._marquer(regle.code, regle.famille, regle.motif, regle.condition)

    # ------------------------------------------------------------------ toutes les tables
    def lignes_illisibles_en_quarantaine(self) -> None:
        self.connexion.execute("""
            INSERT INTO quarantaine
            SELECT table_source, _fichier, _ligne, NULL, 'STRUCTURE', 'LIGNE_ILLISIBLE',
                   'nombre de colonnes incorrect (' || nb_colonnes || ')', contenu_brut, ?
            FROM brut.lignes_illisibles""", [self.controle_le])

    def tout_controler(self, configurations: list[ConfigurationTable]) -> None:
        creer_macros(self.connexion)
        self.lignes_illisibles_en_quarantaine()
        tables_presentes = {table for (table,) in self.connexion.execute("SELECT DISTINCT table_source FROM sources").fetchall()}
        for configuration in configurations:
            if configuration.table not in tables_presentes:
                continue
            bilan = self.controler_table(configuration)
            self.journal(f"  contrôle     {configuration.table:<34} {bilan['acceptees']:>10,} acceptées "
                         f"{bilan['rejetees']:>7,} en quarantaine".replace(",", " "))


__all__ = ["Controleur", "creer_macros", "colonnes_attendues"]
