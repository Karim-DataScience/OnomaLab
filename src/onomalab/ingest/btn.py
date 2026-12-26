"""Export « synonyms » de behindthename.com (CC BY-SA 4.0) : genre et formes liées.

Pas d'étymologie : ces lignes ne comptent jamais comme source d'une origine ou d'un sens.
Les formes liées mêlent variantes et équivalents : ne pas additionner leur popularité.
  python -m onomalab.ingest.btn data/raw/btn_givennames_synonyms.txt
"""

from __future__ import annotations

import sys
from pathlib import Path

from onomalab.console import utf8_stdout
from onomalab.ingest.insee import connecter
from onomalab.normalize import normalize_name

GENRES = {"m": "M", "f": "F", "mf": "Mixte", "fm": "Mixte"}


def lire(chemin: Path) -> list[tuple[str, str, str | None, list[str]]]:
    lignes = []
    for ligne in chemin.read_text(encoding="utf-8-sig").splitlines():
        if not ligne.strip() or ligne.startswith("#"):
            continue
        nom, genre, lies = (ligne.split("\t") + ["", ""])[:3]
        formes = [x for x in lies.split(",") if x]
        lignes.append((nom, normalize_name(nom), GENRES.get(genre), formes))
    return lignes


def main(argv: list[str] | None = None) -> None:
    utf8_stdout()
    chemin = Path((argv or sys.argv[1:])[0])
    lignes = lire(chemin)
    con = connecter(Path("data/processed/onomalab.duckdb"))
    con.execute(
        "CREATE OR REPLACE TABLE btn_prenoms "
        "(prenom VARCHAR, prenom_norm VARCHAR, genre VARCHAR, lies VARCHAR[])"
    )
    con.executemany("INSERT INTO btn_prenoms VALUES (?, ?, ?, ?)", lignes)
    print(f"{len(lignes)} prénoms chargés dans btn_prenoms")
    con.close()


if __name__ == "__main__":
    main()
