"""Écriture des fichiers raw par thème, au format CSV français (séparateur ';', décimale ',', UTF-8).

Les gros fichiers (ventes, achats, mouvements, inventaires) sont découpés par mois :
<theme>/<table>_AAAA-MM.csv. Écrire lot après lot ajoute des lignes aux fichiers
existants ; l'en-tête n'est écrit qu'à la création du fichier.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

SEP, DECIMALE, ENCODAGE = ";", ",", "utf-8"


class Ecrivain:
    def __init__(self, racine: Path):
        self.racine = Path(racine).resolve()
        self.crees: set[Path] = set()
        self.compteurs: dict[str, int] = {}

    def _chemin(self, theme: str, nom: str) -> Path:
        # noms internes uniquement : on refuse tout ce qui pourrait sortir du dossier
        for part in (theme, nom):
            if not part or "/" in part or "\\" in part or ".." in part:
                raise ValueError(f"nom de fichier invalide : {part!r}")
        p = (self.racine / theme / f"{nom}.csv").resolve()
        if self.racine not in p.parents:
            raise ValueError("chemin hors du dossier de sortie")
        return p

    def ecrire(self, theme: str, nom: str, df: pd.DataFrame) -> None:
        p = self._chemin(theme, nom)
        p.parent.mkdir(parents=True, exist_ok=True)
        nouveau = p not in self.crees
        with open(p, "w" if nouveau else "a", encoding=ENCODAGE, newline="") as f:
            df.to_csv(f, sep=SEP, decimal=DECIMALE, index=False, header=nouveau, lineterminator="\n")
        self.crees.add(p)
        self.compteurs[f"{theme}/{nom}"] = self.compteurs.get(f"{theme}/{nom}", 0) + len(df)

    def ecrire_par_mois(self, theme: str, table: str, df: pd.DataFrame, col_date: str) -> None:
        if df.empty:
            return
        mois = pd.to_datetime(df[col_date]).dt.strftime("%Y-%m")
        for m, part in df.groupby(mois.to_numpy(), sort=True):
            self.ecrire(theme, f"{table}_{m}", part)
